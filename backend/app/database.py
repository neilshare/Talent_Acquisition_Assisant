"""数据库会话管理"""

import os

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.models.db import Base


def validate_sqlite_database_url(database_url: str) -> None:
    """Agent_TA currently supports only SQLite + sqlite-vec as its database stack."""
    if not database_url.startswith("sqlite+aiosqlite:///"):
        raise RuntimeError(
            "Agent_TA is configured for SQLite + sqlite-vec only. "
            f"Received DATABASE_URL={database_url!r}."
        )


validate_sqlite_database_url(settings.database_url)

# 确保 data/ 目录存在
_data_dir = os.path.dirname(settings.database_url.replace("sqlite+aiosqlite:///", ""))
if _data_dir and not os.path.exists(_data_dir):
    os.makedirs(_data_dir, exist_ok=True)

engine = create_async_engine(settings.database_url, echo=False)
AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


@event.listens_for(engine.sync_engine, "connect")
def _on_connect(dbapi_connection, _connection_record):
    """每个新连接：加载 sqlite-vec 扩展，启用 WAL 和外键"""
    import sqlite_vec

    # dbapi_connection 是 AsyncAdapt_aiosqlite_connection
    #   其 _connection 是 aiosqlite.Connection
    #     其 _connection 是原生 sqlite3.Connection
    # NOTE: 依赖 aiosqlite 内部实现细节，升级 aiosqlite 时需要验证此路径
    raw_conn = dbapi_connection._connection._connection

    raw_conn.enable_load_extension(True)
    sqlite_vec.load(raw_conn)
    raw_conn.enable_load_extension(False)

    raw_conn.execute("PRAGMA journal_mode=WAL")
    raw_conn.execute("PRAGMA foreign_keys=ON")


async def get_session() -> AsyncSession:
    async with AsyncSessionLocal() as session:
        yield session


async def init_db():
    """创建所有表（开发环境用，生产环境用 alembic）"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
