from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """应用运行配置。"""

    model_config = SettingsConfigDict(env_file=".env", env_prefix="TTS_")

    api_host: str = Field(default="127.0.0.1", description="后端API监听地址")
    api_port: int = Field(default=38000, description="后端API监听端口")
    api_v1_prefix: str = Field(default="/api/v1", description="API v1路径前缀")
    database_url: str = Field(
        default="sqlite:///data/tts_app.db",
        description="SQLModel数据库连接地址",
    )
    frontend_origins: list[str] = Field(
        default_factory=lambda: [
            "http://127.0.0.1:5173",
            "http://localhost:5173",
            "http://127.0.0.1:35173",
            "http://localhost:35173",
        ],
        description="允许跨域访问后端的前端来源",
    )

    @property
    def sqlite_path(self) -> Path | None:
        """返回SQLite数据库文件路径。

        参数:
            无。

        返回:
            当使用SQLite文件数据库时返回路径，否则返回None。

        可能抛出:
            正常解析配置不会主动抛出异常。
        """
        sqlite_prefix = "sqlite:///"
        if not self.database_url.startswith(sqlite_prefix):
            return None

        return Path(self.database_url.removeprefix(sqlite_prefix))


settings = Settings()
