from __future__ import annotations

from pathlib import Path

from loguru import logger

from backend.app.services.audio_processing import get_audio_duration
from backend.app.services.text_segmentation import detect_language

SRT_FILENAME = "subtitles.srt"
SECONDS_PER_HOUR = 3600
SECONDS_PER_MINUTE = 60
MILLISECONDS_PER_SECOND = 1000
MAX_ZERO_DURATION_RATIO = 0.5
DEFAULT_SUBTITLE_SPEED_FACTOR = 1.1
AVERAGE_CHARS_PER_MINUTE = 300
MIN_SUBTITLE_DURATION_SECONDS = 1.0


def generate_subtitle_file_from_audio(
    segments: list[str],
    audio_files: list[str],
    output_dir: str,
) -> str:
    """根据实际音频时长生成SRT字幕。

    参数:
        segments: 文本分段列表。
        audio_files: 与文本分段对应的音频文件列表。
        output_dir: 字幕输出目录。

    返回:
        SRT字幕文件路径。

    可能抛出:
        OSError: 当字幕文件无法写入时抛出。
    """
    if len(segments) != len(audio_files):
        logger.warning("段落数与音频文件数不匹配，使用字幕回退方案")
        return generate_subtitle_file_fallback(segments=segments, output_dir=output_dir)

    durations = [get_audio_duration(audio_file) for audio_file in audio_files]
    zero_duration_count = sum(1 for duration in durations if duration <= 0)
    if zero_duration_count > len(audio_files) * MAX_ZERO_DURATION_RATIO:
        logger.warning("超过半数音频无法获取时长，使用字幕回退方案")
        return generate_subtitle_file_fallback(segments=segments, output_dir=output_dir)

    subtitle_file = Path(output_dir) / SRT_FILENAME
    _write_subtitle_file(
        subtitle_file=subtitle_file,
        segments=segments,
        durations=durations,
    )
    logger.info("基于音频时长生成字幕完成: {}", subtitle_file)
    return str(subtitle_file)


def generate_subtitle_file_fallback(
    segments: list[str],
    output_dir: str,
    speed_factor: float = DEFAULT_SUBTITLE_SPEED_FACTOR,
) -> str:
    """使用文本长度估算时长生成SRT字幕。

    参数:
        segments: 文本分段列表。
        output_dir: 字幕输出目录。
        speed_factor: 语速修正因子。

    返回:
        SRT字幕文件路径。

    可能抛出:
        OSError: 当字幕文件无法写入时抛出。
    """
    first_segment = segments[0] if segments else ""
    language = detect_language(first_segment)
    logger.info("使用字幕回退方案: language={}, speed_factor={}", language, speed_factor)

    durations = [
        max(
            (len(segment) / AVERAGE_CHARS_PER_MINUTE)
            * SECONDS_PER_MINUTE
            / speed_factor,
            MIN_SUBTITLE_DURATION_SECONDS,
        )
        for segment in segments
    ]
    subtitle_file = Path(output_dir) / SRT_FILENAME
    _write_subtitle_file(
        subtitle_file=subtitle_file,
        segments=segments,
        durations=durations,
    )
    return str(subtitle_file)


def format_srt_time(seconds: float) -> str:
    """将秒数格式化为SRT时间。

    参数:
        seconds: 秒数。

    返回:
        SRT时间字符串。

    可能抛出:
        正常数值转换不会主动抛出异常。
    """
    hours = int(seconds // SECONDS_PER_HOUR)
    minutes = int((seconds % SECONDS_PER_HOUR) // SECONDS_PER_MINUTE)
    secs = int(seconds % SECONDS_PER_MINUTE)
    millisecs = int((seconds % 1) * MILLISECONDS_PER_SECOND)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millisecs:03d}"


def _write_subtitle_file(
    subtitle_file: Path,
    segments: list[str],
    durations: list[float],
) -> None:
    """写入SRT字幕文件。

    参数:
        subtitle_file: 字幕文件路径。
        segments: 文本分段列表。
        durations: 每段字幕时长。

    返回:
        None。

    可能抛出:
        OSError: 当字幕文件无法写入时抛出。
    """
    cumulative_time = 0.0

    with subtitle_file.open("w", encoding="utf-8") as file:
        for index, (segment, duration_seconds) in enumerate(
            zip(segments, durations),
            start=1,
        ):
            effective_duration = max(duration_seconds, MIN_SUBTITLE_DURATION_SECONDS)
            start_time = cumulative_time
            end_time = start_time + effective_duration

            # SRT需要固定四行结构：序号、时间范围、字幕文本、空行。
            file.write(f"{index}\n")
            file.write(f"{format_srt_time(start_time)} --> {format_srt_time(end_time)}\n")
            file.write(f"{segment}\n\n")

            cumulative_time = end_time
