from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
OUTPUTS_DIR = Path("outputs")
PARENT_DIRECTORY_PART = ".."


def resolve_project_path(relative_path: str | Path) -> Path:
    """将项目相对路径解析为绝对路径。

    参数:
        relative_path: 项目根目录下的相对路径。

    返回:
        可用于文件系统读写的绝对路径。

    可能抛出:
        ValueError: 当传入绝对路径或试图跳出项目根目录时抛出。
    """
    path = _validate_project_relative_path(relative_path)
    return PROJECT_ROOT / path


def convert_to_project_relative_path(path: str | Path) -> str:
    """将文件系统路径转换为项目相对路径。

    参数:
        path: 文件系统路径，可以是绝对路径或相对路径。

    返回:
        使用正斜杠表示的项目相对路径。

    可能抛出:
        ValueError: 当绝对路径不在项目根目录下时抛出。
    """
    source_path = Path(path)
    if not source_path.is_absolute():
        return _validate_project_relative_path(source_path).as_posix()

    relative_path = source_path.resolve().relative_to(PROJECT_ROOT)
    return relative_path.as_posix()


def _validate_project_relative_path(relative_path: str | Path) -> Path:
    """校验路径是否是安全的项目相对路径。

    参数:
        relative_path: 待校验的路径。

    返回:
        通过校验的Path对象。

    可能抛出:
        ValueError: 当路径为空、为绝对路径或试图跳出项目根目录时抛出。
    """
    path = Path(relative_path)
    if not path.parts:
        raise ValueError("路径不能为空")

    if path.is_absolute():
        raise ValueError("路径必须是项目相对路径")

    if PARENT_DIRECTORY_PART in path.parts:
        raise ValueError("路径不能包含上级目录引用")

    return path
