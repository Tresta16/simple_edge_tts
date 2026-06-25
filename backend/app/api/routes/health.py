from __future__ import annotations

from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
def check_health() -> dict[str, str]:
    """检查后端服务是否正常。

    参数:
        无。

    返回:
        包含服务状态的字典。

    可能抛出:
        正常健康检查不会主动抛出异常。
    """
    return {"status": "ok"}
