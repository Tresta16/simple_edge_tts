from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.app.services.voice_catalog import (
    DEFAULT_VOICE_CATEGORY,
    DEFAULT_VOICE_CHOICE,
    VOICE_CATEGORIES,
    VOICE_OPTIONS,
    fetch_voice_id,
    load_voice_catalog,
)
from backend.scripts.refresh_voice_catalog import build_voice_catalog, count_catalog_voices


def test_builtin_voice_catalog_contains_edge_tts_full_catalog() -> None:
    """验证内置语音目录已经扩展到Edge-TTS全量级别。

    参数:
        无。

    返回:
        无。

    可能抛出:
        AssertionError: 当内置语音数量过少或默认语音不存在时抛出。
    """
    assert len(VOICE_OPTIONS) >= 300
    assert DEFAULT_VOICE_CATEGORY in VOICE_CATEGORIES
    assert DEFAULT_VOICE_CHOICE in VOICE_CATEGORIES[DEFAULT_VOICE_CATEGORY]
    assert fetch_voice_id(DEFAULT_VOICE_CHOICE) == "en-US-AriaNeural"
    assert "英语 · 美国 · en-US" in VOICE_CATEGORIES
    assert "中文 · 中国大陆（普通话） · zh-CN" in VOICE_CATEGORIES
    assert any("晓晓" in voice_label for voice_label in VOICE_OPTIONS)


def test_load_voice_catalog_from_json_file(tmp_path: Path) -> None:
    """验证语音目录可以从JSON文件加载。

    参数:
        tmp_path: pytest提供的临时目录。

    返回:
        无。

    可能抛出:
        AssertionError: 当加载出的分类、默认值或语音ID不符合预期时抛出。
    """
    catalog_path = tmp_path / "voice_catalog.json"
    catalog_path.write_text(
        json.dumps(
            {
                "default_category": "English · en-US",
                "default_voice": "en-US-AriaNeural · Female · English",
                "categories": {
                    "English · en-US": {
                        "en-US-AriaNeural · Female · English": "en-US-AriaNeural",
                    }
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    categories, default_category, default_voice = load_voice_catalog(catalog_path)

    assert default_category == "English · en-US"
    assert default_voice == "en-US-AriaNeural · Female · English"
    assert categories[default_category][default_voice] == "en-US-AriaNeural"


def test_load_voice_catalog_rejects_missing_default(tmp_path: Path) -> None:
    """验证语音目录会拒绝不存在的默认语音。

    参数:
        tmp_path: pytest提供的临时目录。

    返回:
        无。

    可能抛出:
        AssertionError: 当缺失默认语音没有触发RuntimeError时抛出。
    """
    catalog_path = tmp_path / "voice_catalog.json"
    catalog_path.write_text(
        json.dumps(
            {
                "default_category": "English · en-US",
                "default_voice": "missing",
                "categories": {
                    "English · en-US": {
                        "en-US-AriaNeural · Female · English": "en-US-AriaNeural",
                    }
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    with pytest.raises(RuntimeError, match="默认语音不存在"):
        load_voice_catalog(catalog_path)


def test_build_voice_catalog_from_edge_tts_payload() -> None:
    """验证刷新脚本能把Edge-TTS原始语音转换为项目目录。

    参数:
        无。

    返回:
        无。

    可能抛出:
        AssertionError: 当生成的分类、默认语音或统计数量不符合预期时抛出。
    """
    catalog = build_voice_catalog(
        voices=[
            {
                "ShortName": "en-US-AriaNeural",
                "Locale": "en-US",
                "Gender": "Female",
                "FriendlyName": "Microsoft Aria Online (Natural) - English (United States)",
                "VoiceTag": {
                    "ContentCategories": ["News", "Novel"],
                    "VoicePersonalities": ["Positive", "Confident"],
                },
            },
            {
                "ShortName": "zh-CN-XiaoxiaoNeural",
                "Locale": "zh-CN",
                "Gender": "Female",
                "FriendlyName": "Microsoft Xiaoxiao Online (Natural) - Chinese (Mandarin, Simplified)",
                "VoiceTag": {
                    "ContentCategories": ["News", "Novel"],
                    "VoicePersonalities": ["Warm"],
                },
            },
        ]
    )

    assert catalog["default_category"] == "英语 · 美国 · en-US"
    assert catalog["default_voice"] == "Aria · 女声 · 新闻/小说 · 积极/自信 · en-US-AriaNeural"
    assert "中文 · 中国大陆（普通话） · zh-CN" in catalog["categories"]
    assert count_catalog_voices(catalog) == 2
