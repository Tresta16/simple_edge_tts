from __future__ import annotations

import uuid

from pydantic import BaseModel, Field


class TtsRequest(BaseModel):
    """前端提交的TTS生成请求。"""

    text: str = Field(..., min_length=1, description="需要转换为语音的文本")
    voice_choice: str = Field(..., description="界面显示的语音选项名称")
    speed_percent: float = Field(
        default=100.0,
        ge=50.0,
        le=200.0,
        description="语速百分比，100表示正常语速",
    )
    output_dir: str | None = Field(default=None, description="可选的项目相对输出目录")
    custom_name: str | None = Field(default=None, description="可选的下载包名称")


class DeleteTtsJobsRequest(BaseModel):
    """批量删除TTS历史任务请求。"""

    job_ids: list[uuid.UUID] = Field(
        ...,
        min_length=1,
        max_length=200,
        description="需要删除的TTS任务ID列表",
    )


class DeleteTtsJobsResponse(BaseModel):
    """批量删除TTS历史任务响应。"""

    deleted_job_ids: list[uuid.UUID] = Field(default_factory=list, description="已删除的任务ID")
    missing_job_ids: list[uuid.UUID] = Field(default_factory=list, description="不存在的任务ID")
    blocked_running_job_ids: list[uuid.UUID] = Field(
        default_factory=list,
        description="因仍在运行而未删除的任务ID",
    )
    failed_job_ids: list[uuid.UUID] = Field(default_factory=list, description="输出文件清理失败的任务ID")
    deleted_paths: list[str] = Field(default_factory=list, description="已删除的项目相对输出路径")
    failed_paths: list[str] = Field(default_factory=list, description="清理失败的项目相对输出路径")


class GeneratedFile(BaseModel):
    """后端生成的单个文件信息。"""

    label: str = Field(..., description="文件用途标签")
    filename: str = Field(..., description="文件名")
    path: str = Field(..., description="后端本地文件的项目相对路径")
    url: str | None = Field(default=None, description="可供前端下载的URL")


class FailedSegment(BaseModel):
    """生成失败的文本段落摘要。"""

    index: int = Field(..., description="段落序号")
    error: str = Field(..., description="失败原因")
    text_preview: str = Field(..., description="失败段落的文本预览")


class TtsResponse(BaseModel):
    """TTS生成响应。"""

    message: str = Field(..., description="面向用户的处理结果摘要")
    session_id: str = Field(..., description="输出会话目录名")
    output_dir: str = Field(..., description="项目相对输出目录路径")
    text_length: int = Field(..., description="输入文本长度")
    segment_count: int = Field(..., description="文本分段数量")
    audio_count: int = Field(..., description="成功生成的音频数量")
    total_duration_seconds: float = Field(..., description="音频总时长")
    files: list[GeneratedFile] = Field(default_factory=list, description="生成文件")
    failed_segments: list[FailedSegment] = Field(
        default_factory=list,
        description="失败段落",
    )


class VoiceCatalogResponse(BaseModel):
    """语音选项目录响应。"""

    categories: dict[str, dict[str, str]] = Field(..., description="语音分类")
    default_category: str = Field(..., description="默认语音分类")
    default_voice: str = Field(..., description="默认语音选项")


class ExtractTextResponse(BaseModel):
    """文档文本提取响应。"""

    text: str = Field(..., description="提取出的文本")
