from __future__ import annotations

import re

from loguru import logger

DEFAULT_MAX_SEGMENT_CHARS = 500
CHINESE_TEXT_RATIO_THRESHOLD = 0.3


def convert_speed_percent_to_edge_rate(speed_percent: float) -> str:
    """将前端语速百分比转换为Edge-TTS rate参数。

    参数:
        speed_percent: 前端语速百分比，100表示正常语速。

    返回:
        Edge-TTS需要的rate字符串，例如+25%或-25%。

    可能抛出:
        正常数值格式化不会主动抛出异常。
    """
    if speed_percent == 100:
        return "+0%"

    if speed_percent > 100:
        return f"+{speed_percent - 100:.0f}%"

    return f"-{100 - speed_percent:.0f}%"


def detect_language(text: str) -> str:
    """粗略检测文本主要语言。

    参数:
        text: 待检测文本。

    返回:
        chinese或english。

    可能抛出:
        正常正则统计不会主动抛出异常。
    """
    chinese_chars = len(re.findall(r"[\u4e00-\u9fff]", text))
    english_words = len(re.findall(r"\b[a-zA-Z]+\b", text))

    # 用比例判断中文主导，避免中英文混排时少量英文单词误导字幕估时。
    if chinese_chars > len(text) * CHINESE_TEXT_RATIO_THRESHOLD:
        return "chinese"

    if english_words > 0:
        return "english"

    return "chinese"


def segment_text_by_sentence(
    text: str,
    max_chars: int = DEFAULT_MAX_SEGMENT_CHARS,
) -> list[str]:
    """按段落和句子拆分TTS文本。

    参数:
        text: 清理后的输入文本。
        max_chars: 单个分段建议最大字符数。

    返回:
        适合逐段送入TTS服务的文本列表。

    可能抛出:
        正常字符串处理不会主动抛出异常。
    """
    logger.info("开始句子分段: chars={}, max_chars={}", len(text), max_chars)
    segments: list[str] = []

    for paragraph in text.split("\n"):
        paragraph_segments = _segment_paragraph(paragraph=paragraph, max_chars=max_chars)
        segments.extend(paragraph_segments)

    logger.info("句子分段完成: segments={}", len(segments))
    return segments


def _segment_paragraph(paragraph: str, max_chars: int) -> list[str]:
    """拆分单个段落并尽量保留句子完整性。

    参数:
        paragraph: 单个输入段落。
        max_chars: 单个分段建议最大字符数。

    返回:
        段落拆分后的句子组。

    可能抛出:
        正常字符串处理不会主动抛出异常。
    """
    cleaned_paragraph = paragraph.strip()
    if not cleaned_paragraph:
        return []

    paragraph_segments: list[str] = []
    current_segment = ""

    for sentence in re.split(r"[.!?。！？]+", cleaned_paragraph):
        sentence_with_punctuation = _append_sentence_punctuation(sentence)
        if not sentence_with_punctuation:
            continue

        if (
            current_segment
            and len(current_segment) + len(sentence_with_punctuation) > max_chars
        ):
            # 超过建议长度时才换段，优先保留上一组句子的语义完整性。
            paragraph_segments.append(current_segment.strip())
            current_segment = sentence_with_punctuation
            continue

        current_segment = _append_to_segment(current_segment, sentence_with_punctuation)

    if current_segment.strip():
        paragraph_segments.append(current_segment.strip())

    return paragraph_segments


def _append_sentence_punctuation(sentence: str) -> str:
    """为正则拆出的句子补回适合TTS停顿的标点。

    参数:
        sentence: 不包含句末标点的句子。

    返回:
        带句末标点的句子；空句子返回空字符串。

    可能抛出:
        正常字符串处理不会主动抛出异常。
    """
    cleaned_sentence = sentence.strip()
    if not cleaned_sentence:
        return ""

    if re.search(r"[\u4e00-\u9fff]", cleaned_sentence):
        return f"{cleaned_sentence}。"

    return f"{cleaned_sentence}."


def _append_to_segment(current_segment: str, sentence: str) -> str:
    """把句子追加到当前分段。

    参数:
        current_segment: 当前正在累积的分段。
        sentence: 即将追加的句子。

    返回:
        追加后的分段文本。

    可能抛出:
        正常字符串拼接不会主动抛出异常。
    """
    if current_segment:
        return f"{current_segment} {sentence}"

    return sentence
