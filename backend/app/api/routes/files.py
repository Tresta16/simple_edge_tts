from __future__ import annotations

import tempfile
import uuid
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from backend.app.core.db import SessionDep
from backend.app.schemas import ExtractTextResponse
from backend.app.services.document_reader import read_text_file
from backend.app.services.tts_service import find_generated_file, get_tts_job_record

router = APIRouter()


@router.post("/extract-text", response_model=ExtractTextResponse)
async def extract_text_from_file(file: UploadFile = File(...)) -> ExtractTextResponse:
    """从上传文档中提取文本，供前端填充TTS输入框。

    参数:
        file: 前端上传的TXT、DOC或DOCX文件。

    返回:
        提取出的纯文本内容。

    可能抛出:
        HTTPException: 当文件缺少名称、读取失败或格式不受支持时抛出。
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="上传文件缺少文件名")

    suffix = Path(file.filename).suffix
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
        # python-docx需要文件路径；先写入临时文件再解析，避免把上传内容长期落盘。
        temp_file.write(await file.read())
        temp_file_path = Path(temp_file.name)

    try:
        content = read_text_file(temp_file_path)
    except (OSError, ValueError) as error:
        raise HTTPException(status_code=400, detail=f"读取文件失败: {error}") from error
    finally:
        # 无论读取成功还是失败，都删除临时文件，避免长期占用磁盘。
        temp_file_path.unlink(missing_ok=True)

    return ExtractTextResponse(text=content)


@router.get("/{job_id}/{filename}")
def download_generated_file(
    job_id: uuid.UUID,
    filename: str,
    session: SessionDep,
) -> FileResponse:
    """下载某个任务生成的文件。

    参数:
        job_id: TTS任务ID。
        filename: 要下载的文件名。
        session: 当前请求的数据库会话。

    返回:
        文件响应。

    可能抛出:
        HTTPException: 任务或文件不存在时抛出。
    """
    if "/" in filename or "\\" in filename:
        raise HTTPException(status_code=400, detail="非法文件名")

    job = get_tts_job_record(session=session, job_id=job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="TTS任务不存在")

    file_path = find_generated_file(job=job, filename=filename)
    if file_path is None:
        raise HTTPException(status_code=404, detail="文件不存在")

    return FileResponse(path=file_path, filename=file_path.name)
