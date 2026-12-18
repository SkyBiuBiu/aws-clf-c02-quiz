#!/usr/bin/env bash
# 服务器端部署脚本：拉取指定 tag → 切流 → 健康检查 → 失败自动回滚
# 用法: bash deploy.sh <tag>   例: bash deploy.sh v1.0.5
set -euo pipefail

IMAGE="${IMAGE:-ghcr.io/skybiubiu/aws-clf-c02-quiz}"
NAME="aws-quiz"
PORT="80"
ROOT="/opt/aws-quiz"
CURRENT="$ROOT/current"
PREVIOUS="$ROOT/previous"
DATA="$ROOT/data"
LOG="$ROOT/deploy.log"
TAG="${1:-}"

log() { echo "[$(date '+%F %T')] $*" | tee -a "$LOG"; }

if [ -z "$TAG" ]; then
  log "ERROR: 未提供 tag。用法: bash deploy.sh <tag>"
  exit 1
fi

mkdir -p "$DATA"

# 记录切换前的 tag 作为回滚目标
OLD_TAG=""
[ -f "$CURRENT" ] && OLD_TAG="$(cat "$CURRENT" | tr -d '\n')"
log "部署开始: target=$TAG, previous=$OLD_TAG"

# 1) 拉取新镜像
log "拉取镜像 $IMAGE:$TAG"
docker pull "$IMAGE:$TAG" || { log "ERROR: 镜像拉取失败"; exit 1; }

# 2) 启动新容器（临时名，避免影响当前服务）
docker rm -f "${NAME}_new" >/dev/null 2>&1 || true
docker run -d --name "${NAME}_new" \
  --restart unless-stopped \
  -p "${PORT}:80" \
  -v "$DATA:/app/data" \
  -e DB_PATH=/app/data/quiz.db \
  "$IMAGE:$TAG" >/dev/null
log "新容器 ${NAME}_new 已启动"

# 3) 健康检查（最多 30s）
health_ok=0
for i in $(seq 1 15); do
  if curl -fsS "http://127.0.0.1:${PORT}/health" >/dev/null 2>&1; then
    health_ok=1
    break
  fi
  sleep 2
done

if [ "$health_ok" -ne 1 ]; then
  log "健康检查失败，执行回滚"
  docker rm -f "${NAME}_new" >/dev/null 2>&1 || true
  if [ -n "$OLD_TAG" ] && docker image inspect "$IMAGE:$OLD_TAG" >/dev/null 2>&1; then
    docker run -d --name "$NAME" --restart unless-stopped \
      -p "${PORT}:80" -v "$DATA:/app/data" \
      -e DB_PATH=/app/data/quiz.db "$IMAGE:$OLD_TAG" >/dev/null
    log "已回滚到 $OLD_TAG"
  fi
  echo "$OLD_TAG" > "$CURRENT"
  exit 1
fi

# 4) 切流：停旧容器 → 临时容器改名为正式容器
docker rm -f "$NAME" >/dev/null 2>&1 || true
docker rename "${NAME}_new" "$NAME"
echo "$TAG" > "$CURRENT"
[ -n "$OLD_TAG" ] && echo "$OLD_TAG" > "$PREVIOUS" || : > "$PREVIOUS"

# 5) 清理悬空镜像（保留最近 3 个 tag，回收磁盘）
docker image prune -f >/dev/null 2>&1 || true

log "部署成功: $TAG 正在运行 (端口 $PORT), 回滚目标=$OLD_TAG"
curl -fsS "http://127.0.0.1:${PORT}/health" || true
