from __future__ import annotations

from collections.abc import Generator
from typing import Annotated

from fastapi import Depends
from sqlalchemy import text
from sqlmodel import Session, SQLModel, create_engine

from backend.app.core.config import settings

TTS_JOB_TABLE_NAME = "ttsjob"
SQLITE_PROGRESS_PERCENT_COLUMN = "progress_percent"
SQLITE_PROGRESS_MESSAGE_COLUMN = "progress_message"

connect_args = {"check_same_thread": False} if settings.sqlite_path is not None else {}
engine = create_engine(settings.database_url, connect_args=connect_args)


def init_db() -> None:
    """初始化数据库结构。

    参数:
        无。

    返回:
        None。

    可能抛出:
        数据库连接或建表失败时会抛出SQLAlchemy相关异常。
    """
    sqlite_path = settings.sqlite_path
    if sqlite_path is not None:
        # SQLite文件数据库需要先确保父目录存在。
        sqlite_path.parent.mkdir(parents=True, exist_ok=True)

    SQLModel.metadata.create_all(engine)
    if sqlite_path is not None:
        _ensure_sqlite_tts_job_progress_columns()


def _ensure_sqlite_tts_job_progress_columns() -> None:
    """补齐本地SQLite历史表的进度列。

    参数:
        无。

    返回:
        None。

    可能抛出:
        数据库连接或ALTER TABLE失败时会抛出SQLAlchemy相关异常。
    """
    existing_columns = _fetch_sqlite_table_columns(TTS_JOB_TABLE_NAME)

    with engine.begin() as connection:
        if SQLITE_PROGRESS_PERCENT_COLUMN not in existing_columns:
            # 当前项目还没有Alembic；本地SQLite阶段用幂等列补齐保证旧库可继续启动。
            connection.execute(
                text(
                    f"ALTER TABLE {TTS_JOB_TABLE_NAME} "
                    f"ADD COLUMN {SQLITE_PROGRESS_PERCENT_COLUMN} INTEGER DEFAULT 0"
                )
            )

        if SQLITE_PROGRESS_MESSAGE_COLUMN not in existing_columns:
            connection.execute(
                text(
                    f"ALTER TABLE {TTS_JOB_TABLE_NAME} "
                    f"ADD COLUMN {SQLITE_PROGRESS_MESSAGE_COLUMN} VARCHAR"
                )
            )


def _fetch_sqlite_table_columns(table_name: str) -> set[str]:
    """读取SQLite表的列名集合。

    参数:
        table_name: 需要检查的表名。

    返回:
        表中已存在的列名集合。

    可能抛出:
        数据库连接或PRAGMA查询失败时会抛出SQLAlchemy相关异常。
    """
    with engine.connect() as connection:
        rows = connection.execute(text(f"PRAGMA table_info({table_name})")).mappings()
        return {str(row["name"]) for row in rows}


def get_session() -> Generator[Session, None, None]:
    """创建一次请求使用的数据库会话。

    参数:
        无。

    返回:
        生成器形式的SQLModel Session，供FastAPI依赖注入使用。

    可能抛出:
        数据库连接失败时会抛出SQLAlchemy相关异常。
    """
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]
