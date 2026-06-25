from __future__ import annotations

from pathlib import Path
from typing import TypedDict

import edge_tts
from loguru import logger
from pydub import AudioSegment

from backend.app.services.tts_generation_types import TtsProgressReporter

SEGMENT_AUDIO_FILENAME_TEMPLATE = "segment_{index:02d}.mp3"
PADDED_AUDIO_FILENAME_TEMPLATE = "padded_segment_{index:02d}.wav"
PADDING_WORK_DIR_NAME = "_audio_work"
MP3_FORMAT = "mp3"
WAV_FORMAT = "wav"
FINAL_MP3_BITRATE = "192k"
MIN_ESTIMATED_AUDIO_DURATION_SECONDS = 1.0
AVERAGE_MP3_BITRATE_KBPS = 128
BYTES_PER_KILOBIT = 1024 / 8


class FailedAudioSegment(TypedDict):
    """音频分段生成失败摘要。"""

    index: int
    error: str
    text_preview: str


async def generate_audio_segments(
    segments: list[str],
    voice: str,
    rate: str,
    output_dir: str,
    progress: TtsProgressReporter | None = None,
) -> tuple[list[str], list[FailedAudioSegment]]:
    """调用Edge-TTS逐段生成音频文件。

    参数:
        segments: 已拆分的TTS文本段落。
        voice: Edge-TTS语音ID。
        rate: Edge-TTS语速参数。
        output_dir: 输出目录。
        progress: 可选进度回调。

    返回:
        成功音频路径列表和失败段落摘要列表。

    可能抛出:
        单段生成异常会被记录并加入失败列表，不会中断其他段落。
    """
    logger.info("开始生成音频: segments={}, voice={}, rate={}", len(segments), voice, rate)
    audio_files: list[str] = []
    failed_segments: list[FailedAudioSegment] = []

    for index, segment in enumerate(segments, start=1):
        _report_segment_start(progress=progress, index=index, segment_count=len(segments))
        output_file = Path(output_dir) / SEGMENT_AUDIO_FILENAME_TEMPLATE.format(index=index)

        try:
            # Edge-TTS是外部网络服务，每段失败只记录该段，保留已成功的音频产物。
            communicate = edge_tts.Communicate(segment, voice, rate=rate)
            await communicate.save(str(output_file))
            audio_files.append(str(output_file))
            logger.debug("音频分段生成成功: {}", output_file)
        except Exception as error:
            logger.exception("音频分段生成失败: index={}", index)
            failed_segments.append(
                FailedAudioSegment(
                    index=index,
                    error=str(error),
                    text_preview=segment[:80],
                )
            )
            continue

        _report_segment_done(progress=progress, index=index, segment_count=len(segments))

    logger.info("音频生成完成: success={}, failed={}", len(audio_files), len(failed_segments))
    return audio_files, failed_segments


def get_audio_duration(audio_file_path: str | Path) -> float:
    """获取音频时长。

    参数:
        audio_file_path: 音频文件路径，支持MP3和内部WAV工作文件。

    返回:
        音频时长秒数；无法获取时返回0.0。

    可能抛出:
        不向调用方抛出异常，读取失败会记录日志并尝试估算。
    """
    path = Path(audio_file_path)
    if not path.is_file():
        logger.warning("音频文件不存在: {}", path)
        return 0.0

    try:
        audio = AudioSegment.from_file(path)
        return len(audio) / 1000.0
    except Exception:
        logger.exception("pydub获取音频时长失败: {}", path)

    return _estimate_audio_duration_from_size(path)


def merge_audio_files(audio_files: list[str], output_dir: str) -> str:
    """合并多个音频文件并只在最终产物编码一次MP3。

    参数:
        audio_files: 待合并的音频文件路径列表，优先传入内部WAV工作文件。
        output_dir: 合并文件输出目录。

    返回:
        合并后的完整音频路径。

    可能抛出:
        RuntimeError: 当没有有效音频或合并失败时抛出。
    """
    valid_audio_files = [audio_file for audio_file in audio_files if Path(audio_file).is_file()]
    if not valid_audio_files:
        raise RuntimeError("没有找到有效的音频文件")

    merged_audio_path = Path(output_dir) / "complete_audio.mp3"

    try:
        # 先加载第一段，再串接后续分段，保持旧版输出顺序不变。
        combined_audio = AudioSegment.from_file(valid_audio_files[0])
        for audio_file in valid_audio_files[1:]:
            combined_audio += AudioSegment.from_file(audio_file)

        combined_audio.export(
            merged_audio_path,
            format=MP3_FORMAT,
            bitrate=FINAL_MP3_BITRATE,
        )
        logger.info("音频合并成功: {}", merged_audio_path)
        return str(merged_audio_path)
    except Exception as error:
        logger.exception("音频合并失败")
        raise RuntimeError(f"音频合并失败: {error}") from error


def pad_audio_files(
    audio_files: list[str],
    leading_silence_ms: int,
    trailing_silence_ms: int,
) -> list[str]:
    """为分段音频创建带留白的WAV工作文件。

    参数:
        audio_files: 已生成的MP3文件路径列表。
        leading_silence_ms: 头部留白毫秒数。
        trailing_silence_ms: 尾部留白毫秒数。

    返回:
        可供字幕、时长和合并使用的音频路径列表。

    可能抛出:
        不向调用方抛出异常；单个文件处理失败会记录日志并继续。
    """
    leading_silence = AudioSegment.silent(duration=leading_silence_ms)
    trailing_silence = AudioSegment.silent(duration=trailing_silence_ms)
    padded_audio_files: list[str] = []

    for index, audio_file in enumerate(audio_files, start=1):
        try:
            audio_path = Path(audio_file)
            if not audio_path.is_file():
                logger.warning("跳过不存在的音频留白处理文件: {}", audio_file)
                continue

            work_dir = audio_path.parent / PADDING_WORK_DIR_NAME
            work_dir.mkdir(parents=True, exist_ok=True)
            padded_audio_path = work_dir / PADDED_AUDIO_FILENAME_TEMPLATE.format(index=index)

            # 原始MP3已经是有损编码，不能覆盖它；内部改用WAV承载留白和拼接，避免中间步骤再次MP3编码。
            audio = AudioSegment.from_file(audio_path)
            padded_audio = leading_silence + audio + trailing_silence
            padded_audio.export(padded_audio_path, format=WAV_FORMAT)
            padded_audio_files.append(str(padded_audio_path))
        except Exception:
            logger.exception("音频留白处理失败: {}", audio_file)
            if Path(audio_file).is_file():
                padded_audio_files.append(audio_file)

    return padded_audio_files


def _report_segment_start(
    progress: TtsProgressReporter | None,
    index: int,
    segment_count: int,
) -> None:
    """报告单段音频开始生成。

    参数:
        progress: 可选进度回调。
        index: 当前段落序号。
        segment_count: 总段落数。

    返回:
        None。

    可能抛出:
        正常回调转发不会主动抛出异常。
    """
    if progress is None:
        return

    current_progress = 0.2 + 0.6 * (index - 1) / segment_count
    progress(current_progress, desc=f"正在生成第 {index}/{segment_count} 段音频...")


def _report_segment_done(
    progress: TtsProgressReporter | None,
    index: int,
    segment_count: int,
) -> None:
    """报告单段音频生成完成。

    参数:
        progress: 可选进度回调。
        index: 当前段落序号。
        segment_count: 总段落数。

    返回:
        None。

    可能抛出:
        正常回调转发不会主动抛出异常。
    """
    if progress is None:
        return

    completed_progress = 0.2 + 0.6 * index / segment_count
    progress(completed_progress, desc=f"第 {index}/{segment_count} 段音频生成完成")


def _estimate_audio_duration_from_size(audio_file_path: Path) -> float:
    """根据文件大小粗略估算MP3时长。

    参数:
        audio_file_path: MP3文件路径。

    返回:
        估算时长秒数。

    可能抛出:
        不向调用方抛出异常，读取大小失败时返回0.0。
    """
    try:
        estimated_duration = audio_file_path.stat().st_size / (
            AVERAGE_MP3_BITRATE_KBPS * BYTES_PER_KILOBIT
        )
        return max(estimated_duration, MIN_ESTIMATED_AUDIO_DURATION_SECONDS)
    except OSError:
        logger.exception("文件大小估算音频时长失败: {}", audio_file_path)
        return 0.0
