"""
FastAPI 应用入口
启动时自动加载向量存储，提供 RAG 问答服务
"""

import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from api.chat import router, init_vector_store
from db.database import init_db, close_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期：启动/关闭"""
    # startup
    print("正在初始化向量存储...")
    success = init_vector_store()
    if success:
        print("系统启动完成，RAG 问答服务已就绪")
    else:
        print("系统启动完成（未加载知识库，请运行 build.py 构建）")

    try:
        await init_db()
    except Exception as e:
        print(f"⚠ DB 连接失败: {e}")
        print("系统将继续运行，但数据库功能不可用")

    yield

    # shutdown
    await close_db()


app = FastAPI(title="核聚变知识库 RAG 系统", lifespan=lifespan)

app.include_router(router)


# 挂载静态文件（Vue 前端页面）
static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir, html=True), name="static")


@app.get("/")
async def root():
    """根路径返回前端页面"""
    from fastapi.responses import FileResponse
    index_path = os.path.join(static_dir, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "前端页面未构建，请先运行 npm run build"}


@app.get("/status")
async def status():
    """系统状态检查"""
    from api.chat import vector_store
    from sqlalchemy import text
    from db.database import async_session_maker

    status_info = {"status": "running"}
    if vector_store is not None:
        status_info["vector_count"] = vector_store.count
        status_info["dimension"] = vector_store.dimension
    else:
        status_info["vector_store"] = "not_loaded"

    # 检查数据库连接
    try:
        async with async_session_maker() as s:
            await s.execute(text("SELECT 1"))
        status_info["database"] = "connected"
    except Exception:
        status_info["database"] = "disconnected"

    return status_info


if __name__ == "__main__":
    import uvicorn
    import socket

    def _find_free_port(start=8000, max_tries=10):
        for port in range(start, start + max_tries):
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                if s.connect_ex(("127.0.0.1", port)) != 0:
                    return port
        return start

    port = _find_free_port(8000)
    if port != 8000:
        print(f"端口 8000 被占用，自动切换到 {port}")
    uvicorn.run("main:app", host="127.0.0.1", port=port, reload=True)
