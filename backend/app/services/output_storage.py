from __future__ import annotations

import tempfile
from pathlib import Path

from loguru import logger

from backend.app.core.paths import PROJECT_ROOT

AUTO_CLEANUP_HOURS = 2
TEST_WRITE_FILENAME = "test_write.tmp"


def ensure_output_dir(output_dir: str | Path) -> str:
    """确保输出目录存在且可写。

    参数:
        output_dir: 已通过项目路径安全检查的输出目录。

    返回:
        可写输出目录的字符串路径。

    可能抛出:
        OSError: 当目录创建或写入测试失败且回退目录也不可用时抛出。
    """
    output_path = Path(output_dir)
    try:
        _create_and_probe_output_dir(output_path)
        return str(output_path)
    except OSError:
        logger.exception("输出目录不可用，尝试回退到默认outputs目录: {}", output_path)

    fallback_path = PROJECT_ROOT / "outputs"
    try:
        _create_and_probe_output_dir(fallback_path)
        return str(fallback_path)
    except OSError:
        logger.exception("默认outputs目录不可用，尝试回退到临时目录")

    temp_dir = Path(tempfile.mkdtemp())
    logger.warning("最终回退到临时目录: {}，建议检查项目目录权限", temp_dir)
    return str(temp_dir)


def _create_and_probe_output_dir(output_path: Path) -> None:
    """创建目录并执行写入探测。

    参数:
        output_path: 待创建和验证的目录。

    返回:
        None。

    可能抛出:
        OSError: 当目录创建或写入测试失败时抛出。
    """
    output_path.mkdir(parents=True, exist_ok=True)
    test_file = output_path / TEST_WRITE_FILENAME
    test_file.write_text("test", encoding="utf-8")
    test_file.unlink(missing_ok=True)
