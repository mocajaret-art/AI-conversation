# ============================================================
# Dockerfile — 核聚变 RAG 系统
# 多阶段构建：依赖缓存层 + 应用层
# ============================================================

FROM python:3.13-slim AS builder

WORKDIR /app

# 只复制依赖清单，利用 Docker 层缓存
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt


# ── 运行阶段 ──
FROM python:3.13-slim

WORKDIR /app

# 从 builder 复制已安装的依赖
COPY --from=builder /usr/local/lib/python3.13/site-packages /usr/local/lib/python3.13/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# 复制应用代码
COPY . .

# 确保 crewai 存储目录存在
RUN mkdir -p .crewai_storage .crewai_creds vector_data

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
