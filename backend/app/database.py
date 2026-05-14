"""数据库会话管理"""

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.models.db import Base

engine = create_async_engine(settings.database_url, echo=False, pool_size=10)
AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_session() -> AsyncSession:
    async with AsyncSessionLocal() as session:
        yield session


async def init_db():
    """创建所有表（开发环境用，生产环境用 alembic）"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
