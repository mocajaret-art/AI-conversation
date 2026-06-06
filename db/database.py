"""
db/database.py
数据库引擎与会话管理
从 .sqlenv 加载配置，提供 async engine / session / FastAPI 依赖
"""

import asyncio
import os
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase


# ── 从 .sqlenv 加载配置 ──

def _load_sqlenv() -> dict:
    """从环境变量或 .sqlenv 文件读取数据库配置
    环境变量优先（Docker 场景），.sqlenv 文件次之（本地开发）
    """
    env_var_map = {
        "DB_HOST": "host", "DB_PORT": "port", "DB_USER": "user",
        "DB_PASSWORD": "password", "DB_NAME": "db", "DB_ECHO": "echo",
    }
    config = {
        "host": "localhost",
        "port": "5432",
        "user": "postgres",
        "password": "postgres",
        "db": "fusion_rag",
        "echo": "false",
    }
    # 1. 环境变量优先
    for env_key, cfg_key in env_var_map.items():
        val = os.environ.get(env_key)
        if val is not None:
            if cfg_key == "echo":
                config[cfg_key] = val.lower() == "true"
            else:
                config[cfg_key] = val.strip()
    # 2. .sqlenv 文件补充（环境变量未设置时生效）
    env_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".sqlenv")
    if os.path.exists(env_path):
        with open(env_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, val = line.partition("=")
                key = key.strip().lower()
                cfg_key = {"db_host": "host", "db_port": "port", "db_user": "user",
                           "db_password": "password", "db_name": "db", "db_echo": "echo"}.get(key)
                if cfg_key and os.environ.get(key.upper()) is None:
                    if cfg_key == "echo":
                        config[cfg_key] = val.lower() == "true"
                    else:
                        config[cfg_key] = val.strip()
    return config


_cfg = _load_sqlenv()

DATABASE_URL = (
    f"postgresql+asyncpg://{_cfg['user']}:{_cfg['password']}"
    f"@{_cfg['host']}:{_cfg['port']}/{_cfg['db']}"
)

engine = create_async_engine(DATABASE_URL, echo=_cfg["echo"], pool_size=5, max_overflow=10)

async_session_maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def init_db():
    """启动时创建所有表（开发环境用，生产建议 Alembic）"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("✓ DB 已连接，表已就绪")


async def close_db():
    """关闭数据库连接池"""
    await engine.dispose()
    print("✓ DB 连接已关闭")


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI 依赖注入：获取异步数据库会话"""
    async with async_session_maker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


def sync_run_async(coro):
    """
    在同步函数中等待异步协程结果。
    用于 graph 节点等无法直接 await 的上下文。
    通过 run_coroutine_threadsafe 避免阻塞事件循环。
    """
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    future = asyncio.run_coroutine_threadsafe(coro, loop)
    return future.result()
