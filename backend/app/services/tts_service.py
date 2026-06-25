from __future__ import annotations

import uuid
import shutil
from pathlib import Path

from loguru import logger
from sqlmodel import Session, func, select

import backend.app.core.db as db
from backend.app.core.paths import (
    OUTPUTS_DIR,
    convert_to_project_relative_path,
    resolve_project_path,
)
from backend.app.models import (
    INITIAL_PROGRESS_PERCENT,
    SUCCEEDED_PROGRESS_PERCENT,
    TtsJob,
    TtsJobPublic,
    build_text_preview,
    get_utc_now,
    map_job_to_public,
    serialize_generated_files,
)
from backend.app.schemas import DeleteTtsJobsResponse, GeneratedFile, TtsRequest, TtsResponse
from backend.app.services.tts_generation import generate_tts_artifacts, validate_tts_request

PERCENT_SCALE = 100
INITIAL_PROGRESS_MESSAGE = "任务已创建，等待开始生成"
START_PROGRESS_MESSAGE = "正在初始化生成任务..."
FAILED_PROGRESS_MESSAGE = "生成失败"
SUCCEEDED_PROGRESS_MESSAGE = "生成完成"
RUNNING_JOB_STATUS = "running"
MAX_BATCH_DELETE_COUNT = 200


async def create_tts_job(session: Session, request: TtsRequest) -> TtsJobPublic:
    """创建TTS历史任务。

    参数:
        session: 当前请求的数据库会话。
        request: 前端提交的TTS生成请求。

    返回:
        初始任务详情，后台生成会随后更新进度和结果。

    可能抛出:
        ValueError: 当请求参数不合法时抛出。
    """
    text = validate_tts_request(request)
    job = TtsJob(
        text_preview=build_text_preview(text),
        text_length=len(text),
        voice_choice=request.voice_choice,
        speed_percent=request.speed_percent,
        custom_name=request.custom_name,
        status="running",
        progress_percent=INITIAL_PROGRESS_PERCENT,
        progress_message=INITIAL_PROGRESS_MESSAGE,
        updated_at=get_utc_now(),
    )
    session.add(job)
    session.commit()
    session.refresh(job)
    return _map_job_to_public_with_file_urls(job)


async def run_tts_job(job_id: uuid.UUID, request: TtsRequest) -> None:
    """在后台执行TTS任务并持续写入进度。

    参数:
        job_id: 已创建的任务ID。
        request: 前端提交的TTS生成请求。

    返回:
        None。

    可能抛出:
        不向后台任务调用方抛出异常，失败会写入任务状态并记录日志。
    """
    with Session(db.engine) as session:
        job = session.get(TtsJob, job_id)
        if job is None:
            logger.error("后台TTS任务不存在: {}", job_id)
            return

        _mark_job_progress(
            session=session,
            job=job,
            progress=0.01,
            message=START_PROGRESS_MESSAGE,
        )

        try:
            result = await generate_tts_artifacts(
                request=request,
                progress_callback=lambda progress, desc: _mark_job_progress(
                    session=session,
                    job=job,
                    progress=progress,
                    message=desc,
                ),
            )
        except (ValueError, RuntimeError) as error:
            _mark_job_failed(session=session, job=job, error_message=str(error))
            return
        except Exception as error:
            _mark_job_failed(session=session, job=job, error_message=str(error))
            logger.exception("TTS任务执行失败")
            return

        _mark_job_succeeded(session=session, job=job, result=result)


def list_tts_jobs(session: Session, offset: int = 0, limit: int = 50) -> list[TtsJobPublic]:
    """查询TTS历史任务列表。

    参数:
        session: 当前请求的数据库会话。
        offset: 跳过的记录数量。
        limit: 返回的最大记录数量。

    返回:
        任务详情列表，按创建时间倒序排列。

    可能抛出:
        数据库查询失败时会抛出SQLAlchemy相关异常。
    """
    statement = select(TtsJob).order_by(TtsJob.created_at.desc()).offset(offset).limit(limit)
    jobs = session.exec(statement).all()
    return [_map_job_to_public_with_file_urls(job) for job in jobs]


def count_tts_jobs(session: Session) -> int:
    """统计TTS历史任务总数。

    参数:
        session: 当前请求的数据库会话。

    返回:
        历史任务总数。

    可能抛出:
        数据库查询失败时会抛出SQLAlchemy相关异常。
    """
    statement = select(func.count()).select_from(TtsJob)
    return session.exec(statement).one()


def get_tts_job(session: Session, job_id: uuid.UUID) -> TtsJobPublic | None:
    """按ID查询一个TTS任务。

    参数:
        session: 当前请求的数据库会话。
        job_id: 任务ID。

    返回:
        找到时返回任务详情，否则返回None。

    可能抛出:
        数据库查询失败时会抛出SQLAlchemy相关异常。
    """
    job = session.get(TtsJob, job_id)
    if job is None:
        return None

    return _map_job_to_public_with_file_urls(job)


def get_tts_job_record(session: Session, job_id: uuid.UUID) -> TtsJob | None:
    """按ID查询原始TTS任务记录。

    参数:
        session: 当前请求的数据库会话。
        job_id: 任务ID。

    返回:
        找到时返回数据库记录，否则返回None。

    可能抛出:
        数据库查询失败时会抛出SQLAlchemy相关异常。
    """
    return session.get(TtsJob, job_id)


def delete_tts_job(session: Session, job_id: uuid.UUID) -> bool:
    """删除一个TTS历史任务记录及其输出文件。

    参数:
        session: 当前请求的数据库会话。
        job_id: 需要删除的任务ID。

    返回:
        删除成功返回True；任务不存在返回False。

    可能抛出:
        ValueError: 当任务仍在运行时抛出，避免后台生成流程继续写入已删除记录。
        RuntimeError: 当输出文件清理失败时抛出。
        数据库提交失败时会抛出SQLAlchemy相关异常。
    """
    result = delete_tts_jobs(session=session, job_ids=[job_id])

    if result.missing_job_ids:
        return False

    if result.blocked_running_job_ids:
        raise ValueError("运行中的任务暂不支持删除，请等待生成结束后再删除")

    if result.failed_job_ids:
        raise RuntimeError("删除任务输出文件失败，请检查文件占用或权限后重试")

    return True


def delete_tts_jobs(session: Session, job_ids: list[uuid.UUID]) -> DeleteTtsJobsResponse:
    """批量删除TTS历史任务及其输出文件。

    参数:
        session: 当前请求的数据库会话。
        job_ids: 需要删除的任务ID列表。

    返回:
        批量删除结果，包含已删除、缺失、运行中阻塞和文件清理失败的任务。

    可能抛出:
        ValueError: 当任务ID数量超过批量删除上限时抛出。
        数据库提交失败时会抛出SQLAlchemy相关异常。
    """
    unique_job_ids = _deduplicate_job_ids(job_ids)
    if len(unique_job_ids) > MAX_BATCH_DELETE_COUNT:
        raise ValueError(f"一次最多删除 {MAX_BATCH_DELETE_COUNT} 个任务")

    result = DeleteTtsJobsResponse()

    for job_id in unique_job_ids:
        job = session.get(TtsJob, job_id)
        if job is None:
            result.missing_job_ids.append(job_id)
            continue

        if job.status == RUNNING_JOB_STATUS:
            result.blocked_running_job_ids.append(job_id)
            continue

        try:
            result.deleted_paths.extend(_delete_job_output_paths(job))
        except OSError:
            logger.exception("删除TTS任务输出文件失败: {}", job_id)
            result.failed_job_ids.append(job_id)
            result.failed_paths.extend(_collect_job_output_path_labels(job))
            continue

        session.delete(job)
        result.deleted_job_ids.append(job_id)

    session.commit()
    logger.info(
        "批量删除TTS历史任务完成: deleted={}, missing={}, blocked={}, failed={}",
        len(result.deleted_job_ids),
        len(result.missing_job_ids),
        len(result.blocked_running_job_ids),
        len(result.failed_job_ids),
    )
    return result


def find_generated_file(job: TtsJob, filename: str) -> Path | None:
    """在任务生成文件中查找指定文件。

    参数:
        job: 数据库中的任务记录。
        filename: 需要查找的文件名。

    返回:
        找到且文件存在时返回路径，否则返回None。

    可能抛出:
        正常路径检查不会主动抛出异常。
    """
    for generated_file in _map_job_to_public_with_file_urls(job).generated_files:
        if generated_file.filename != filename:
            continue

        try:
            path = resolve_project_path(generated_file.path)
        except ValueError:
            logger.warning("跳过非法生成文件路径: {}", generated_file.path)
            continue

        if path.is_file():
            return path

    return None


def _deduplicate_job_ids(job_ids: list[uuid.UUID]) -> list[uuid.UUID]:
    """按原始顺序去重任务ID。

    参数:
        job_ids: 前端提交的任务ID列表。

    返回:
        去重后的任务ID列表。

    可能抛出:
        正常列表处理不会主动抛出异常。
    """
    seen_job_ids: set[uuid.UUID] = set()
    unique_job_ids: list[uuid.UUID] = []

    for job_id in job_ids:
        if job_id in seen_job_ids:
            continue

        seen_job_ids.add(job_id)
        unique_job_ids.append(job_id)

    return unique_job_ids


def _delete_job_output_paths(job: TtsJob) -> list[str]:
    """删除任务对应的输出目录或输出文件。

    参数:
        job: 需要删除输出产物的任务记录。

    返回:
        已删除的项目相对路径列表。

    可能抛出:
        OSError: 当文件被占用、权限不足或文件系统删除失败时抛出。
    """
    deleted_paths: list[str] = []

    for output_path in _collect_deletable_output_paths(job):
        deleted_path = _delete_output_path(output_path)
        if deleted_path is not None:
            deleted_paths.append(deleted_path)

    return deleted_paths


def _collect_deletable_output_paths(job: TtsJob) -> list[Path]:
    """收集允许删除的任务输出路径。

    参数:
        job: 需要清理输出产物的任务记录。

    返回:
        可安全删除的项目内outputs路径列表。

    可能抛出:
        正常路径收集不会主动抛出异常。
    """
    output_paths: list[Path] = []
    output_dir = _resolve_deletable_output_path(job.output_dir)
    if output_dir is not None:
        output_paths.append(output_dir)
        if output_dir.exists():
            return output_paths

    for generated_file in map_job_to_public(job).generated_files:
        file_path = _resolve_deletable_output_path(generated_file.path)
        if file_path is None or file_path in output_paths:
            continue

        output_paths.append(file_path)

    return output_paths


def _resolve_deletable_output_path(path_value: str | None) -> Path | None:
    """把数据库路径解析成允许删除的outputs目录内路径。

    参数:
        path_value: 数据库保存的路径，可能是新相对路径或旧绝对路径。

    返回:
        可删除时返回绝对路径，否则返回None。

    可能抛出:
        正常路径校验不会主动向调用方抛出异常。
    """
    if path_value is None:
        return None

    try:
        relative_path = convert_to_project_relative_path(path_value)
        path_parts = Path(relative_path).parts
        if len(path_parts) < 2 or path_parts[0] != OUTPUTS_DIR.name:
            logger.warning("跳过非outputs目录的删除路径: {}", relative_path)
            return None

        return resolve_project_path(relative_path)
    except ValueError:
        logger.warning("跳过非法删除路径: {}", path_value)
        return None


def _delete_output_path(output_path: Path) -> str | None:
    """删除单个输出路径。

    参数:
        output_path: 已校验为项目outputs目录内的绝对路径。

    返回:
        删除成功时返回项目相对路径；路径不存在时返回None。

    可能抛出:
        OSError: 当文件系统删除失败时抛出。
    """
    if not output_path.exists() and not output_path.is_symlink():
        return None

    relative_path = convert_to_project_relative_path(output_path)
    if output_path.is_symlink() or output_path.is_file():
        output_path.unlink()
    elif output_path.is_dir():
        shutil.rmtree(output_path)
    else:
        return None

    return relative_path


def _collect_job_output_path_labels(job: TtsJob) -> list[str]:
    """收集任务输出路径标签，用于批量删除失败响应。

    参数:
        job: 文件清理失败的任务记录。

    返回:
        可以暴露给前端的项目相对路径列表。

    可能抛出:
        正常路径收集不会主动抛出异常。
    """
    path_labels: list[str] = []

    for output_path in _collect_deletable_output_paths(job):
        try:
            path_labels.append(convert_to_project_relative_path(output_path))
        except ValueError:
            logger.warning("跳过无法展示的删除失败路径: {}", output_path)

    return path_labels


def _mark_job_succeeded(session: Session, job: TtsJob, result: TtsResponse) -> None:
    """将任务标记为成功并写入输出摘要。

    参数:
        session: 当前请求的数据库会话。
        job: 需要更新的任务记录。
        result: TTS生成结果。

    返回:
        None。

    可能抛出:
        数据库提交失败时会抛出SQLAlchemy相关异常。
    """
    files = _rewrite_file_urls(job_id=job.id, files=result.files)
    job.status = "succeeded"
    job.progress_percent = SUCCEEDED_PROGRESS_PERCENT
    job.progress_message = SUCCEEDED_PROGRESS_MESSAGE
    job.output_dir = result.output_dir
    job.segment_count = result.segment_count
    job.audio_count = result.audio_count
    job.total_duration_seconds = result.total_duration_seconds
    job.complete_audio_path = _find_file_path(files=files, label="完整音频")
    job.subtitle_path = _find_file_path(files=files, label="字幕文件")
    job.package_path = _find_file_path(files=files, label="下载包")
    job.generated_files_json = serialize_generated_files(files)
    job.error_message = None
    job.updated_at = get_utc_now()
    session.add(job)
    session.commit()
    session.refresh(job)


def _mark_job_failed(session: Session, job: TtsJob, error_message: str) -> None:
    """将任务标记为失败。

    参数:
        session: 当前请求的数据库会话。
        job: 需要更新的任务记录。
        error_message: 失败原因。

    返回:
        None。

    可能抛出:
        数据库提交失败时会抛出SQLAlchemy相关异常。
    """
    job.status = "failed"
    job.progress_message = FAILED_PROGRESS_MESSAGE
    job.error_message = error_message
    job.updated_at = get_utc_now()
    session.add(job)
    session.commit()
    session.refresh(job)


def _mark_job_progress(
    session: Session,
    job: TtsJob,
    progress: float,
    message: str | None,
) -> None:
    """更新任务生成进度。

    参数:
        session: 当前后台任务使用的数据库会话。
        job: 需要更新的任务记录。
        progress: 0到1之间的生成进度。
        message: 当前生成阶段说明。

    返回:
        None。

    可能抛出:
        数据库提交失败时会抛出SQLAlchemy相关异常。
    """
    job.progress_percent = _convert_progress_to_percent(progress)
    job.progress_message = message
    job.updated_at = get_utc_now()
    session.add(job)
    session.commit()
    session.refresh(job)


def _convert_progress_to_percent(progress: float) -> int:
    """将0到1之间的进度转换为百分比整数。

    参数:
        progress: 生成进度比例。

    返回:
        限制在0到100之间的百分比整数。

    可能抛出:
        正常数值转换不会主动抛出异常。
    """
    bounded_progress = min(max(progress, 0.0), 1.0)
    return round(bounded_progress * PERCENT_SCALE)


def _rewrite_file_urls(job_id: uuid.UUID, files: list[GeneratedFile]) -> list[GeneratedFile]:
    """将生成文件URL改写为按任务ID下载。

    参数:
        job_id: 任务ID。
        files: 原始生成文件列表。

    返回:
        URL指向新版文件下载接口的文件列表。

    可能抛出:
        正常数据转换不会主动抛出异常。
    """
    return [
        GeneratedFile(
            label=file.label,
            filename=file.filename,
            path=file.path,
            url=f"/api/v1/files/{job_id}/{file.filename}",
        )
        for file in files
    ]


def _map_job_to_public_with_file_urls(job: TtsJob) -> TtsJobPublic:
    """将任务记录转换为API响应并补齐文件下载URL。

    参数:
        job: 数据库中的TTS任务记录。

    返回:
        文件路径已归一化、下载URL已补齐的任务详情。

    可能抛出:
        当数据库记录字段类型异常时可能抛出Pydantic校验异常。
    """
    public_job = map_job_to_public(job)
    return public_job.model_copy(
        update={
            "generated_files": _rewrite_file_urls(
                job_id=job.id,
                files=public_job.generated_files,
            )
        }
    )


def _find_file_path(files: list[GeneratedFile], label: str) -> str | None:
    """按标签查找生成文件路径。

    参数:
        files: 生成文件列表。
        label: 文件用途标签。

    返回:
        找到时返回文件路径，否则返回None。

    可能抛出:
        正常列表遍历不会主动抛出异常。
    """
    for file in files:
        if file.label == label:
            return file.path

    return None
