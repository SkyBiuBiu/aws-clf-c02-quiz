# syntax=docker/dockerfile:1

# ---------- Stage 1: 构建前端 ----------
FROM node:22-alpine AS frontend
WORKDIR /build
# 使用国内 npm 镜像源，避免境外下载缓慢
RUN npm config set registry https://registry.npmmirror.com
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ---------- Stage 2: 运行后端 + 静态页 ----------
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 \
    DB_PATH=/app/data/quiz.db \
    PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple/ \
    PIP_TRUSTED_HOST=mirrors.aliyun.com
WORKDIR /app

COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/main.py ./
COPY backend/questions.json ./
COPY --from=frontend /build/dist ./static

RUN mkdir -p /app/data

EXPOSE 80
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:80/health', timeout=2)" || exit 1

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "80"]
