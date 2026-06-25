from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.main import api_router
from backend.app.core.config import settings
from backend.app.core.db import init_db


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """管理FastAPI应用生命周期。

    参数:
        app: FastAPI应用实例。

    返回:
        异步上下文生成器。

    可能抛出:
        数据库初始化失败时会抛出SQLAlchemy相关异常。
    """
    # 应用启动时初始化SQLite表结构，避免首次请求才发现数据库不可用。
    init_db()
    yield


def create_app() -> FastAPI:
    """创建模板化FastAPI应用。

    参数:
        无。

    返回:
        FastAPI应用实例。

    可能抛出:
        正常创建应用不会主动抛出异常。
    """
    fastapi_app = FastAPI(title="TTS API", version="0.2.0", lifespan=lifespan)

    # 允许本地React开发服务器访问API。
    fastapi_app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.frontend_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    fastapi_app.include_router(api_router, prefix=settings.api_v1_prefix)
    return fastapi_app


app = create_app()
