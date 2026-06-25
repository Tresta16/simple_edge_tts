from __future__ import annotations

from pathlib import Path

from docx import Document
from loguru import logger

SUPPORTED_TEXT_ENCODINGS = ("utf-8", "gbk", "gb2312", "utf-16", "latin-1")
TXT_FILE_SUFFIX = ".txt"
DOC_FILE_SUFFIXES = {".doc", ".docx"}


def read_text_file(file_path: str | Path) -> str:
    """读取上传文档中的文本内容。

    参数:
        file_path: 已保存到本地临时文件的文档路径。

    返回:
        文档中的纯文本内容。

    可能抛出:
        ValueError: 当路径为空、格式不支持或文本编码无法识别时抛出。
        OSError: 当文件无法读取时抛出。
    """
    path = Path(file_path)
    if not path:
        raise ValueError("文件路径不能为空")

    file_suffix = path.suffix.lower()
    logger.info("正在读取上传文件: path={}, suffix={}", path, file_suffix)

    if file_suffix == TXT_FILE_SUFFIX:
        return _read_text_with_known_encodings(path)

    if file_suffix in DOC_FILE_SUFFIXES:
        return _read_word_document(path)

    raise ValueError(f"不支持的文件格式: {file_suffix}")


def _read_text_with_known_encodings(file_path: Path) -> str:
    """使用常见编码依次尝试读取TXT文本。

    参数:
        file_path: TXT文件路径。

    返回:
        解码后的文本内容。

    可能抛出:
        ValueError: 所有候选编码都无法解码时抛出。
        OSError: 文件读取失败时抛出。
    """
    for encoding in SUPPORTED_TEXT_ENCODINGS:
        try:
            # 用户上传的TXT可能来自Windows或Office环境，所以按常见中文编码兜底。
            content = file_path.read_text(encoding=encoding)
            logger.info("上传TXT读取成功: encoding={}, chars={}", encoding, len(content))
            return content
        except UnicodeDecodeError:
            logger.debug("上传TXT编码尝试失败: encoding={}", encoding)

    raise ValueError("无法识别文件编码")


def _read_word_document(file_path: Path) -> str:
    """读取Word文档段落文本。

    参数:
        file_path: DOC或DOCX文件路径。

    返回:
        按换行拼接后的段落文本。

    可能抛出:
        python-docx解析失败时会抛出包内异常。
    """
    document = Document(file_path)
    paragraphs = [paragraph.text for paragraph in document.paragraphs]
    content = "\n".join(paragraphs)
    logger.info(
        "上传Word文档读取成功: paragraphs={}, chars={}",
        len(paragraphs),
        len(content),
    )
    return content
