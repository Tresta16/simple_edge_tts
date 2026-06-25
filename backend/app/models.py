from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Literal

from sqlmodel import Field, SQLModel

from backend.app.core.paths import convert_to_project_relative_path
from backend.app.schemas import GeneratedFile

JobStatus = Literal["running", "succeeded", "failed"]
JOB_TEXT_PREVIEW_LENGTH = 160
INITIAL_PROGRESS_PERCENT = 0
SUCCEEDED_PROGRESS_PERCENT = 100


def get_utc_now() -> datetime:
    """获取当前UTC时间。

    参数:
        无。

    返回:
        带时区信息的当前UTC时间。

    可能抛出:
        正常获取时间不会主动抛出异常。
    """
    return datetime.now(timezone.utc)


class TtsJob(SQLModel, table=True):
    """TTS生成历史记录。"""

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    text_preview: str = Field(index=True, max_length=JOB_TEXT_PREVIEW_LENGTH)
    text_length: int = Field(default=0)
    voice_choice: str = Field(index=True)
    speed_percent: float = Field(default=100.0)
    custom_name: str | None = Field(default=None)
    status: str = Field(default="running", index=True)
    progress_percent: int = Field(default=INITIAL_PROGRESS_PERCENT)
    progress_message: str | None = Field(default=None)
    output_dir: str | None = Field(default=None)
    complete_audio_path: str | None = Field(default=None)
    subtitle_path: str | None = Field(default=None)
    package_path: str | None = Field(default=None)
    generated_files_json: str = Field(default="[]")
    segment_count: int = Field(default=0)
    audio_count: int = Field(default=0)
    total_duration_seconds: float = Field(default=0.0)
    error_message: str | None = Field(default=None)
    created_at: datetime = Field(default_factory=get_utc_now, index=True)
    updated_at: datetime = Field(default_factory=get_utc_now)


class TtsJobPublic(SQLModel):
    """返回给前端的TTS任务详情。"""

    id: uuid.UUID
    text_preview: str
    text_length: int
    voice_choice: str
    speed_percent: float
    custom_name: str | None
    status: str
    progress_percent: int
    progress_message: str | None
    output_dir: str | None
    complete_audio_path: str | None
    subtitle_path: str | None
    package_path: str | None
    segment_count: int
    audio_count: int
    total_duration_seconds: float
    error_message: str | None
    created_at: datetime
    updated_at: datetime
    generated_files: list[GeneratedFile] = Field(default_factory=list)


class TtsJobsPublic(SQLModel):
    """TTS任务列表响应。"""

    data: list[TtsJobPublic]
    count: int


def build_text_preview(text: str) -> str:
    """生成用于历史列表展示的文本预览。

    参数:
        text: 原始输入文本。

    返回:
        最多160字符的单行预览。

    可能抛出:
        正常字符串处理不会主动抛出异常。
    """
    normalized_text = " ".join(text.strip().split())
    return normalized_text[:JOB_TEXT_PREVIEW_LENGTH]


def serialize_generated_files(files: list[GeneratedFile]) -> str:
    """将生成文件列表序列化为JSON字符串。

    参数:
        files: 生成文件对象列表。

    返回:
        JSON字符串。

    可能抛出:
        当文件对象无法序列化时会抛出ValueError。
    """
    return json.dumps(
        [file.model_dump() for file in files],
        ensure_ascii=False,
    )


def deserialize_generated_files(raw_files: str) -> list[GeneratedFile]:
    """从JSON字符串恢复生成文件列表。

    参数:
        raw_files: 数据库中保存的JSON字符串。

    返回:
        生成文件对象列表。

    可能抛出:
        JSON损坏时会返回空列表，不向调用方抛出异常。
    """
    try:
        payload = json.loads(raw_files or "[]")
    except json.JSONDecodeError:
        return []

    return [GeneratedFile.model_validate(item) for item in payload]


def normalize_optional_project_path(path: str | None) -> str | None:
    """将可选路径归一化为项目相对路径。

    参数:
        path: 数据库中保存的路径，可能是新格式相对路径，也可能是旧格式绝对路径。

    返回:
        可安全返回给API消费者的路径；无法归一化时返回None。

    可能抛出:
        正常归一化不会向调用方抛出异常。
    """
    if path is None:
        return None

    try:
        return convert_to_project_relative_path(path)
    except ValueError:
        return None


def normalize_generated_files(files: list[GeneratedFile]) -> list[GeneratedFile]:
    """归一化生成文件路径。

    参数:
        files: 从数据库JSON中恢复出的生成文件列表。

    返回:
        路径字段统一为项目相对路径的生成文件列表。

    可能抛出:
        正常归一化不会向调用方抛出异常。
    """
    normalized_files: list[GeneratedFile] = []

    for file in files:
        normalized_files.append(
            GeneratedFile(
                label=file.label,
                filename=file.filename,
                path=normalize_optional_project_path(file.path) or file.filename,
                url=file.url,
            )
        )

    return normalized_files


def map_job_to_public(job: TtsJob) -> TtsJobPublic:
    """将数据库任务模型转换为API响应模型。

    参数:
        job: 数据库中的TTS任务记录。

    返回:
        前端可直接消费的任务详情。

    可能抛出:
        当数据库记录字段类型异常时可能抛出Pydantic校验异常。
    """
    return TtsJobPublic(
        id=job.id,
        text_preview=job.text_preview,
        text_length=job.text_length,
        voice_choice=job.voice_choice,
        speed_percent=job.speed_percent,
        custom_name=job.custom_name,
        status=job.status,
        progress_percent=job.progress_percent,
        progress_message=job.progress_message,
        output_dir=normalize_optional_project_path(job.output_dir),
        complete_audio_path=normalize_optional_project_path(job.complete_audio_path),
        subtitle_path=normalize_optional_project_path(job.subtitle_path),
        package_path=normalize_optional_project_path(job.package_path),
        segment_count=job.segment_count,
        audio_count=job.audio_count,
        total_duration_seconds=job.total_duration_seconds,
        error_message=job.error_message,
        created_at=job.created_at,
        updated_at=job.updated_at,
        generated_files=normalize_generated_files(
            deserialize_generated_files(job.generated_files_json)
        ),
    )
