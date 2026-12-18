#!/usr/bin/env bash
# 服务器端本地构建部署：下载源码 tar → docker build → 切流 → 健康检查 → 失败自动回滚
# 用法: bash deploy-local.sh <tag>
# 说明：国内服务器拉 GHCR 大镜像极慢，改为本地构建；GHCR 仅作版本存档。
set -euo pipefail

IMAGE="${IMAGE:-ghcr.io/skybiubiu/aws-clf-c02-quiz}"
REPO="${REPO:-SkyBiuBiu/aws-clf-c02-quiz}"
NAME="aws-quiz"
PORT="80"
ROOT="/opt/aws-quiz"
CURRENT="$ROOT/current"
PREVIOUS="$ROOT/previous"
DATA="$ROOT/data"
LOG="$ROOT/deploy.log"
SRCROOT="$ROOT/src"
TAG="${1:-}"

log() { echo "[$(date '+%F %T')] $*" | tee -a "$LOG"; }

if [ -z "$TAG" ]; then
  log "ERROR: 未提供 tag。用法: bash deploy-local.sh <tag>"
  exit 1
fi

mkdir -p "$DATA" "$SRCROOT"

OLD_TAG=""
[ -f "$CURRENT" ] && OLD_TAG="$(tr -d '\n' < "$CURRENT")"
log "部署开始: tag=$TAG, previous=$OLD_TAG (本地构建模式)"

# 1) 下载指定 tag 的源码 tar（github codeload 在国内可访问）
SRC_DIR="$SRCROOT/$TAG"
rm -rf "$SRC_DIR" "$SRCROOT/${TAG}.tar.gz"
if ! curl -fsSL --max-time 120 \
    "https://codeload.github.com/${REPO}/tar.gz/refs/tags/${TAG}" \
    -o "$SRCROOT/${TAG}.tar.gz"; then
  log "ERROR: 源码下载失败 (tag=$TAG)"
  exit 1
fi
mkdir -p "$SRC_DIR"
tar -xzf "$SRCROOT/${TAG}.tar.gz" -C "$SRC_DIR" --strip-components=1
log "源码已下载并解压: $SRC_DIR"

# 2) 本地构建镜像（基础镜像走国内加速器，pip/npm 源可达）
log "开始本地 docker build..."
if ! docker build -t "$IMAGE:$TAG" "$SRC_DIR"; then
  log "ERROR: 镜像构建失败"
  exit 1
fi
log "镜像构建成功: $IMAGE:$TAG"

# 3) 停掉占用 80 的旧正式容器，再启动新容器（短暂中断，秒级）
docker rm -f "${NAME}_new" >/dev/null 2>&1 || true
docker rm -f "$NAME" >/dev/null 2>&1 || true
docker run -d --name "${NAME}_new" \
  --restart unless-stopped \
  -p "${PORT}:80" \
  -v "$DATA:/app/data" \
  -e DB_PATH=/app/data/quiz.db \
  "$IMAGE:$TAG" >/dev/null
log "新容器 ${NAME}_new 已启动"

# 4) 健康检查（最多 60s）
health_ok=0
for i in $(seq 1 30); do
  if curl -fsS "http://127.0.0.1:${PORT}/health" >/dev/null 2>&1; then
    health_ok=1; break
  fi
  sleep 2
done

if [ "$health_ok" -ne 1 ]; then
  log "健康检查失败，回滚到 $OLD_TAG"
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

# 5) 切流
docker rm -f "$NAME" >/dev/null 2>&1 || true
docker rename "${NAME}_new" "$NAME"
echo "$TAG" > "$CURRENT"
[ -n "$OLD_TAG" ] && echo "$OLD_TAG" > "$PREVIOUS" || : > "$PREVIOUS"

# 6) 清理旧源码目录（保留最近 3 个 tag），回收磁盘
ls -1dt "$SRCROOT"/*/ 2>/dev/null | tail -n +4 | xargs -r rm -rf
docker image prune -f >/dev/null 2>&1 || true

log "部署成功: $TAG 运行中 (端口 $PORT), 回滚目标=$OLD_TAG"
curl -fsS "http://127.0.0.1:${PORT}/health" || true
