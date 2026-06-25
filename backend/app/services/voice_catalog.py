from __future__ import annotations

import json
from pathlib import Path
from typing import TypeAlias

VoiceCategoryMap: TypeAlias = dict[str, dict[str, str]]

VOICE_CATALOG_PATH = Path(__file__).resolve().parents[1] / "data" / "edge_voice_catalog.json"
INVALID_VOICE_CHOICE_MESSAGE = "无效的语音选择"


def load_voice_catalog(catalog_path: Path = VOICE_CATALOG_PATH) -> tuple[VoiceCategoryMap, str, str]:
    """从JSON数据文件加载Edge-TTS语音目录。

    参数:
        catalog_path: 语音目录JSON文件路径，默认读取项目内置目录。

    返回:
        语音分类映射、默认分类、默认语音展示名。

    可能抛出:
        RuntimeError: 当目录文件不存在、JSON格式错误或缺少必要字段时抛出。
    """
    try:
        raw_catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise RuntimeError(f"语音目录文件不存在: {catalog_path}") from error
    except json.JSONDecodeError as error:
        raise RuntimeError(f"语音目录JSON格式错误: {catalog_path}") from error

    return validate_voice_catalog(raw_catalog=raw_catalog)


def validate_voice_catalog(raw_catalog: object) -> tuple[VoiceCategoryMap, str, str]:
    """校验原始语音目录数据并转换为运行时结构。

    参数:
        raw_catalog: 从JSON解析出的任意对象。

    返回:
        语音分类映射、默认分类、默认语音展示名。

    可能抛出:
        RuntimeError: 当数据不是预期结构或默认值不存在时抛出。
    """
    if not isinstance(raw_catalog, dict):
        raise RuntimeError("语音目录必须是JSON对象")

    raw_categories = raw_catalog.get("categories")
    default_category = raw_catalog.get("default_category")
    default_voice = raw_catalog.get("default_voice")

    if not isinstance(raw_categories, dict) or not raw_categories:
        raise RuntimeError("语音目录缺少categories")
    if not isinstance(default_category, str) or not default_category:
        raise RuntimeError("语音目录缺少default_category")
    if not isinstance(default_voice, str) or not default_voice:
        raise RuntimeError("语音目录缺少default_voice")

    categories = normalize_voice_categories(raw_categories=raw_categories)
    if default_category not in categories:
        raise RuntimeError("默认语音分类不存在")
    if default_voice not in categories[default_category]:
        raise RuntimeError("默认语音不存在于默认分类")

    return categories, default_category, default_voice


def normalize_voice_categories(raw_categories: dict[object, object]) -> VoiceCategoryMap:
    """将JSON中的语音分类对象转换为强类型字典。

    参数:
        raw_categories: JSON中的categories字段。

    返回:
        分类名到语音展示名和Edge-TTS ShortName的映射。

    可能抛出:
        RuntimeError: 当分类名、语音展示名或语音ID不是字符串时抛出。
    """
    categories: VoiceCategoryMap = {}

    for raw_category, raw_voices in raw_categories.items():
        if not isinstance(raw_category, str) or not raw_category:
            raise RuntimeError("语音分类名必须是非空字符串")
        if not isinstance(raw_voices, dict) or not raw_voices:
            raise RuntimeError(f"语音分类不能为空: {raw_category}")

        voices: dict[str, str] = {}
        for raw_label, raw_voice_id in raw_voices.items():
            if not isinstance(raw_label, str) or not raw_label:
                raise RuntimeError(f"语音展示名必须是非空字符串: {raw_category}")
            if not isinstance(raw_voice_id, str) or not raw_voice_id:
                raise RuntimeError(f"语音ID必须是非空字符串: {raw_label}")
            voices[raw_label] = raw_voice_id

        categories[raw_category] = voices

    return categories


VOICE_CATEGORIES, DEFAULT_VOICE_CATEGORY, DEFAULT_VOICE_CHOICE = load_voice_catalog()
VOICE_OPTIONS = {
    label: voice_id
    for category_voices in VOICE_CATEGORIES.values()
    for label, voice_id in category_voices.items()
}


def fetch_voice_id(voice_choice: str) -> str:
    """根据前端展示名称获取Edge-TTS语音ID。

    参数:
        voice_choice: 前端语音选择器中的语音展示名称。

    返回:
        Edge-TTS使用的语音ID。

    可能抛出:
        ValueError: 当语音展示名称不存在时抛出。
    """
    try:
        return VOICE_OPTIONS[voice_choice]
    except KeyError as error:
        raise ValueError(INVALID_VOICE_CHOICE_MESSAGE) from error


def has_voice_choice(voice_choice: str) -> bool:
    """判断语音展示名称是否存在。

    参数:
        voice_choice: 前端提交的语音展示名称。

    返回:
        存在时返回True，否则返回False。

    可能抛出:
        正常字典查询不会主动抛出异常。
    """
    return voice_choice in VOICE_OPTIONS
