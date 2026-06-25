from __future__ import annotations

import re
import zipfile
from datetime import datetime
from pathlib import Path

from loguru import logger

INVALID_FILENAME_PATTERN = re.compile(r'[<>:"/\\|?*]')
DEFAULT_ARCHIVE_PREFIX = "tts_output"
ZIP_SUFFIX = ".zip"


def create_download_package(
    output_dir: str,
    custom_name: str | None = None,
    files_to_include: list[str] | None = None,
) -> str:
    """创建本次TTS生成产物下载包。

    参数:
        output_dir: ZIP文件输出目录。
        custom_name: 用户可选自定义ZIP文件名。
        files_to_include: 本次生成的文件路径列表。

    返回:
        ZIP文件路径。

    可能抛出:
        OSError: 当ZIP文件无法写入时抛出。
    """
    output_path = Path(output_dir)
    zip_path = output_path / _build_zip_filename(custom_name)
    archive_files = _collect_archive_files(
        output_dir=output_path,
        files_to_include=files_to_include or [],
        zip_path=zip_path,
    )

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zip_file:
        for file_path in archive_files:
            # ZIP内部路径尽量保持相对输出目录，便于用户解压后识别文件来源。
            archive_name = _build_archive_name(output_dir=output_path, file_path=file_path)
            zip_file.write(file_path, archive_name)

    logger.info("下载包创建完成: path={}, files={}", zip_path, len(archive_files))
    return str(zip_path)


def _build_zip_filename(custom_name: str | None) -> str:
    """构建安全的ZIP文件名。

    参数:
        custom_name: 用户可选自定义名称。

    返回:
        可安全写入本地文件系统的ZIP文件名。

    可能抛出:
        正常字符串处理不会主动抛出异常。
    """
    if custom_name:
        safe_name = INVALID_FILENAME_PATTERN.sub("_", custom_name)
        return f"{safe_name}{ZIP_SUFFIX}"

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{DEFAULT_ARCHIVE_PREFIX}_{timestamp}{ZIP_SUFFIX}"


def _collect_archive_files(
    output_dir: Path,
    files_to_include: list[str],
    zip_path: Path,
) -> list[Path]:
    """收集需要写入ZIP的有效文件。

    参数:
        output_dir: 输出目录。
        files_to_include: 候选文件路径列表。
        zip_path: 即将生成的ZIP路径。

    返回:
        有效文件路径列表。

    可能抛出:
        正常路径过滤不会主动抛出异常。
    """
    archive_files: list[Path] = []

    for file_value in files_to_include:
        file_path = Path(file_value).resolve()
        if not file_path.is_file():
            logger.debug("跳过不存在的打包文件: {}", file_value)
            continue

        if file_path == zip_path.resolve():
            logger.debug("跳过当前ZIP文件本身: {}", file_path)
            continue

        archive_files.append(file_path)

    if not archive_files:
        logger.warning("没有可打包文件: output_dir={}", output_dir)

    return archive_files


def _build_archive_name(output_dir: Path, file_path: Path) -> str:
    """构建ZIP内部文件名。

    参数:
        output_dir: 输出目录。
        file_path: 实际文件路径。

    返回:
        ZIP内部使用的相对文件名。

    可能抛出:
        正常路径转换不会主动抛出异常。
    """
    try:
        return file_path.relative_to(output_dir.resolve()).as_posix()
    except ValueError:
        return file_path.name
