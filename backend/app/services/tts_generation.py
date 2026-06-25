from __future__ import annotations

from datetime import datetime
from pathlib import Path

from loguru import logger

from backend.app.core.paths import (
    OUTPUTS_DIR,
    convert_to_project_relative_path,
    resolve_project_path,
)
from backend.app.schemas import FailedSegment, GeneratedFile, TtsRequest, TtsResponse
from backend.app.services.archive_service import create_download_package
from backend.app.services.audio_processing import (
    generate_audio_segments,
    get_audio_duration,
    merge_audio_files,
    pad_audio_files,
)
from backend.app.services.output_storage import ensure_output_dir
from backend.app.services.subtitle_service import generate_subtitle_file_from_audio
from backend.app.services.text_segmentation import (
    convert_speed_percent_to_edge_rate,
    segment_text_by_sentence,
)
from backend.app.services.tts_generation_types import ProgressCallback, TtsProgressReporter
from backend.app.services.voice_catalog import fetch_voice_id, has_voice_choice

API_SESSION_PREFIX = "api_session"
AUDIO_LEADING_SILENCE_MS = 120
AUDIO_TRAILING_SILENCE_MS = 80


async def generate_tts_artifacts(
    request: TtsRequest,
    progress_callback: ProgressCallback | None = None,
) -> TtsResponse:
    """生成TTS音频、字幕和下载包。

    参数:
        request: 经过API层校验的TTS生成请求。
        progress_callback: 可选进度回调，用于把生成阶段写入任务状态。

    返回:
        包含输出文件、统计信息和失败段落的响应对象。

    可能抛出:
        ValueError: 当文本或语音选择无效时抛出。
        RuntimeError: 当所有音频段落生成失败时抛出。
    """
    text = validate_tts_request(request)
    voice = fetch_voice_id(request.voice_choice)
    rate = convert_speed_percent_to_edge_rate(request.speed_percent)
    output_dir = _prepare_output_dir(request.output_dir)
    progress = TtsProgressReporter(progress_callback)

    logger.info(
        "API开始TTS处理: voice={}, rate={}, output_dir={}",
        voice,
        rate,
        output_dir,
    )

    progress(0.1, "正在按句子分段...")
    segments = segment_text_by_sentence(text)
    if not segments:
        raise ValueError("文本分段失败，请检查输入内容")

    progress(0.2, f"文本已分割为 {len(segments)} 段，开始生成音频...")
    audio_files, failed_segments = await generate_audio_segments(
        segments=segments,
        voice=voice,
        rate=rate,
        output_dir=output_dir,
        progress=progress,
    )

    if not audio_files:
        raise RuntimeError("音频生成失败，请检查网络连接或稍后重试")

    progress(0.78, "正在优化音频起始留白...")
    padded_audio_files = pad_audio_files(
        audio_files=audio_files,
        leading_silence_ms=AUDIO_LEADING_SILENCE_MS,
        trailing_silence_ms=AUDIO_TRAILING_SILENCE_MS,
    )
    # 原始分段MP3保持不变；字幕、时长和最终合并使用带留白的内部WAV，减少重复MP3编码损耗。
    processing_audio_files = padded_audio_files or audio_files

    progress(0.8, "正在生成精确字幕...")
    subtitle_file = generate_subtitle_file_from_audio(
        segments=segments,
        audio_files=processing_audio_files,
        output_dir=output_dir,
    )

    progress(0.9, "正在合并音频...")
    complete_audio = _try_merge_audio_files(
        audio_files=processing_audio_files,
        output_dir=output_dir,
    )

    files_to_include = [*audio_files]
    if subtitle_file:
        files_to_include.append(subtitle_file)
    if complete_audio:
        files_to_include.append(complete_audio)

    progress(0.95, "正在打包文件...")
    package_file = create_download_package(
        output_dir=output_dir,
        custom_name=request.custom_name.strip()
        if request.custom_name and request.custom_name.strip()
        else None,
        files_to_include=files_to_include,
    )

    total_duration = sum(
        get_audio_duration(audio_file)
        for audio_file in processing_audio_files
        if Path(audio_file).is_file()
    )

    progress(1.0, "生成完成")
    response_files = _build_generated_files(
        audio_files=audio_files,
        subtitle_file=subtitle_file,
        complete_audio=complete_audio,
        package_file=package_file,
    )

    return TtsResponse(
        message="处理完成",
        session_id=Path(output_dir).name,
        output_dir=convert_to_project_relative_path(output_dir),
        text_length=len(text),
        segment_count=len(segments),
        audio_count=len(audio_files),
        total_duration_seconds=round(total_duration, 2),
        files=response_files,
        failed_segments=[
            FailedSegment(
                index=item["index"],
                error=item["error"],
                text_preview=item["text_preview"],
            )
            for item in failed_segments
        ],
    )


def validate_tts_request(request: TtsRequest) -> str:
    """校验TTS请求并返回清理后的文本。

    参数:
        request: 前端提交的TTS生成请求。

    返回:
        去除首尾空白后的文本。

    可能抛出:
        ValueError: 当文本为空或语音选择无效时抛出。
    """
    text = request.text.strip()
    if not text:
        raise ValueError("请输入要转换的文本")

    if not has_voice_choice(request.voice_choice):
        raise ValueError("无效的语音选择")

    return text


def _prepare_output_dir(output_dir: str | None) -> str:
    """准备本次API调用的输出目录。

    参数:
        output_dir: 用户可选指定的输出根目录。

    返回:
        可写的输出目录路径。

    可能抛出:
        ValueError: 当输出目录不是项目相对路径时抛出。
        OSError: 当输出目录创建或写入探测失败时抛出。
    """
    if output_dir and output_dir.strip():
        output_path = resolve_project_path(output_dir.strip())
        return ensure_output_dir(output_path)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    session_dir = OUTPUTS_DIR / f"{API_SESSION_PREFIX}_{timestamp}"
    output_path = resolve_project_path(session_dir)
    return ensure_output_dir(output_path)


def _try_merge_audio_files(audio_files: list[str], output_dir: str) -> str | None:
    """尝试合并音频文件。

    参数:
        audio_files: 已成功生成的分段音频路径。
        output_dir: 输出目录。

    返回:
        合并成功时返回完整音频路径，否则返回None。

    可能抛出:
        不会向调用方抛出合并异常，失败会记录日志并返回None。
    """
    try:
        return merge_audio_files(audio_files, output_dir)
    except RuntimeError:
        logger.exception("API音频合并失败")
        return None


def _build_generated_files(
    audio_files: list[str],
    subtitle_file: str | None,
    complete_audio: str | None,
    package_file: str | None,
) -> list[GeneratedFile]:
    """构建前端可展示和下载的文件列表。

    参数:
        audio_files: 分段音频路径。
        subtitle_file: 字幕文件路径。
        complete_audio: 完整音频路径。
        package_file: ZIP下载包路径。

    返回:
        文件信息列表。

    可能抛出:
        正常路径转换不会主动抛出异常。
    """
    generated_files: list[GeneratedFile] = []

    for index, audio_file in enumerate(audio_files, start=1):
        generated_files.append(
            _build_generated_file(
                label=f"分段音频 {index}",
                file_path=audio_file,
            )
        )

    if subtitle_file:
        generated_files.append(
            _build_generated_file("字幕文件", subtitle_file)
        )

    if complete_audio:
        generated_files.append(
            _build_generated_file("完整音频", complete_audio)
        )

    if package_file:
        generated_files.append(
            _build_generated_file("下载包", package_file)
        )

    return generated_files


def _build_generated_file(
    label: str,
    file_path: str,
) -> GeneratedFile:
    """构建单个生成文件信息。

    参数:
        label: 文件用途标签。
        file_path: 文件本地路径。

    返回:
        单个文件响应对象。

    可能抛出:
        正常路径转换不会主动抛出异常。
    """
    # 生成服务只负责描述本地文件；对外下载URL由任务服务按 job_id 统一重写。
    path = Path(file_path)

    return GeneratedFile(
        label=label,
        filename=path.name,
        path=convert_to_project_relative_path(path),
        url=None,
    )
