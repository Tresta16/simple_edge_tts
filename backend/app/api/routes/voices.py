from __future__ import annotations

from fastapi import APIRouter

from backend.app.schemas import VoiceCatalogResponse
from backend.app.services.voice_catalog import (
    DEFAULT_VOICE_CATEGORY,
    DEFAULT_VOICE_CHOICE,
    VOICE_CATEGORIES,
)

router = APIRouter()


@router.get("", response_model=VoiceCatalogResponse)
def list_voices() -> VoiceCatalogResponse:
    """返回前端可选择的语音目录。

    参数:
        无。

    返回:
        语音分类、默认分类和默认语音。

    可能抛出:
        正常读取内存常量不会主动抛出异常。
    """
    return VoiceCatalogResponse(
        categories=VOICE_CATEGORIES,
        default_category=DEFAULT_VOICE_CATEGORY,
        default_voice=DEFAULT_VOICE_CHOICE,
    )
