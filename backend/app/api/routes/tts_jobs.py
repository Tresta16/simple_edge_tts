from __future__ import annotations

import uuid

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Response

from backend.app.core.db import SessionDep
from backend.app.models import TtsJobPublic, TtsJobsPublic
from backend.app.services.tts_service import (
    count_tts_jobs,
    create_tts_job,
    delete_tts_job,
    delete_tts_jobs,
    get_tts_job,
    list_tts_jobs,
    run_tts_job,
)
from backend.app.schemas import DeleteTtsJobsRequest, DeleteTtsJobsResponse, TtsRequest

router = APIRouter()


@router.post(
    "",
    response_model=TtsJobPublic,
    description="创建TTS任务并在后台执行生成，返回初始任务详情。前端应通过详情接口轮询真实进度。",
)
async def create_job(
    request: TtsRequest,
    session: SessionDep,
    background_tasks: BackgroundTasks,
) -> TtsJobPublic:
    """创建TTS任务并在后台执行生成。

    参数:
        request: TTS生成请求。
        session: 当前请求的数据库会话。
        background_tasks: FastAPI后台任务调度器。

    返回:
        初始任务详情，前端通过详情接口轮询真实进度。

    可能抛出:
        HTTPException: 请求无效或生成失败时抛出。
    """
    try:
        job = await create_tts_job(session=session, request=request)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    background_tasks.add_task(run_tts_job, job.id, request)
    return job


@router.get("", response_model=TtsJobsPublic)
def list_jobs(
    session: SessionDep,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
) -> TtsJobsPublic:
    """查询TTS任务历史列表。

    参数:
        session: 当前请求的数据库会话。
        offset: 跳过的记录数量。
        limit: 返回的最大记录数量。

    返回:
        任务列表和总数。

    可能抛出:
        数据库查询失败时会向上传递异常。
    """
    return TtsJobsPublic(
        data=list_tts_jobs(session=session, offset=offset, limit=limit),
        count=count_tts_jobs(session=session),
    )


@router.post(
    "/batch-delete",
    response_model=DeleteTtsJobsResponse,
    description="批量删除已完成或失败的TTS历史任务，并同步删除outputs下的任务输出目录或文件。",
)
def batch_delete_jobs(
    request: DeleteTtsJobsRequest,
    session: SessionDep,
) -> DeleteTtsJobsResponse:
    """批量删除TTS历史任务和输出文件。

    参数:
        request: 批量删除请求，包含任务ID列表。
        session: 当前请求的数据库会话。

    返回:
        批量删除结果。

    可能抛出:
        HTTPException: 请求无效时抛出400。
    """
    try:
        return delete_tts_jobs(session=session, job_ids=request.job_ids)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.get("/{job_id}", response_model=TtsJobPublic)
def get_job(job_id: uuid.UUID, session: SessionDep) -> TtsJobPublic:
    """查询单个TTS任务详情。

    参数:
        job_id: 任务ID。
        session: 当前请求的数据库会话。

    返回:
        任务详情。

    可能抛出:
        HTTPException: 找不到任务时抛出404。
    """
    job = get_tts_job(session=session, job_id=job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="TTS任务不存在")

    return job


@router.delete(
    "/{job_id}",
    status_code=204,
    description="删除已完成或失败的TTS历史任务，并同步删除outputs下的任务输出目录或文件。",
)
def delete_job(job_id: uuid.UUID, session: SessionDep) -> Response:
    """删除单个TTS历史任务。

    参数:
        job_id: 任务ID。
        session: 当前请求的数据库会话。

    返回:
        204空响应。

    可能抛出:
        HTTPException: 找不到任务时抛出404；任务仍在运行时抛出400。
    """
    try:
        is_deleted = delete_tts_job(session=session, job_id=job_id)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except RuntimeError as error:
        raise HTTPException(status_code=500, detail=str(error)) from error

    if not is_deleted:
        raise HTTPException(status_code=404, detail="TTS任务不存在")

    return Response(status_code=204)
