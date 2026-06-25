from __future__ import annotations

from collections.abc import Callable

ProgressCallback = Callable[[float, str | None], None]


class TtsProgressReporter:
    """后端API使用的进度回调适配器。"""

    def __init__(self, callback: ProgressCallback | None) -> None:
        """初始化进度回调适配器。

        参数:
            callback: 接收0到1之间进度和进度描述的回调函数。

        返回:
            None。

        可能抛出:
            正常初始化不会主动抛出异常。
        """
        self._callback = callback

    def __call__(self, progress: float, desc: str | None = None) -> None:
        """转发进度更新。

        参数:
            progress: 当前进度比例。
            desc: 当前进度说明。

        返回:
            None。

        可能抛出:
            不会主动抛出异常。
        """
        if self._callback is None:
            return

        self._callback(progress, desc)
