#!/usr/bin/env bash
# 服务器端本地构建部署（docker compose 双容器）：下载源码 → 本地构建 api/web 镜像 → 切流 → 健康检查 → 失败回滚
# 用法: bash deploy-local.sh <tag>
# 说明：国内服务器拉 GHCR 大镜像极慢，改为本地构建；GHCR 仅作版本存档。
set -euo pipefail

IMAGE_API="${IMAGE_API:-ghcr.io/skybiubiu/aws-clf-c02-quiz-api}"
IMAGE_WEB="${IMAGE_WEB:-ghcr.io/skybiubiu/aws-clf-c02-quiz-web}"
REPO="${REPO:-SkyBiuBiu/aws-clf-c02-quiz}"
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
log "部署开始: tag=$TAG, previous=$OLD_TAG (compose 本地构建模式)"

# 0) 清理可能存在的旧单容器版本（迁移自 v1.x 单容器架构）
if docker ps -a --format '{{.Names}}' | grep -qx 'aws-quiz'; then
  log "检测到旧单容器 aws-quiz，停止并移除（数据卷保留）"
  docker rm -f aws-quiz >/dev/null 2>&1 || true
fi

# 1) 下载指定 tag 的源码 tar
SRC_DIR="$SRCROOT/$TAG"
rm -rf "$SRC_DIR" "$SRCROOT/${TAG}.tar.gz"
if ! curl -fsSL --max-time 180 \
    "https://codeload.github.com/${REPO}/tar.gz/refs/tags/${TAG}" \
    -o "$SRCROOT/${TAG}.tar.gz"; then
  log "ERROR: 源码下载失败 (tag=$TAG)"
  exit 1
fi
mkdir -p "$SRC_DIR"
tar -xzf "$SRCROOT/${TAG}.tar.gz" -C "$SRC_DIR" --strip-components=1
log "源码已下载并解压: $SRC_DIR"

# 2) 本地构建双镜像（带版本 tag，供回滚使用）
log "开始本地构建 api/web 镜像..."
if ! IMAGE_API="$IMAGE_API" IMAGE_WEB="$IMAGE_WEB" TAG="$TAG" DATA_DIR="$DATA" \
    docker compose -p aws-quiz -f "$SRC_DIR/docker-compose.yml" build; then
  log "ERROR: 镜像构建失败"
  exit 1
fi
log "镜像构建成功: api=$IMAGE_API:$TAG web=$IMAGE_WEB:$TAG"

# 3) 切流：用 compose 起双容器（停掉上一版本容器）
log "启动 compose 服务..."
if ! IMAGE_API="$IMAGE_API" IMAGE_WEB="$IMAGE_WEB" TAG="$TAG" DATA_DIR="$DATA" \
    docker compose -p aws-quiz -f "$SRC_DIR/docker-compose.yml" up -d; then
  log "ERROR: compose up 失败，尝试回滚"
  if [ -n "$OLD_TAG" ]; then
    IMAGE_API="$IMAGE_API" IMAGE_WEB="$IMAGE_WEB" TAG="$OLD_TAG" DATA_DIR="$DATA" \
      docker compose -p aws-quiz -f "$SRC_DIR/docker-compose.yml" up -d >/dev/null 2>&1 || true
    echo "$OLD_TAG" > "$CURRENT"
  fi
  exit 1
fi

# 4) 健康检查（web 的 /health + API 的 /api/meta，最多 60s）
health_ok=0
for i in $(seq 1 30); do
  if curl -fsS "http://127.0.0.1/health" >/dev/null 2>&1 && \
     curl -fsS "http://127.0.0.1/api/meta" >/dev/null 2>&1; then
    health_ok=1; break
  fi
  sleep 2
done

if [ "$health_ok" -ne 1 ]; then
  log "健康检查失败，回滚到 $OLD_TAG"
  IMAGE_API="$IMAGE_API" IMAGE_WEB="$IMAGE_WEB" TAG="$TAG" DATA_DIR="$DATA" \
    docker compose -p aws-quiz -f "$SRC_DIR/docker-compose.yml" down >/dev/null 2>&1 || true
  if [ -n "$OLD_TAG" ] && \
     docker image inspect "$IMAGE_WEB:$OLD_TAG" >/dev/null 2>&1 && \
     docker image inspect "$IMAGE_API:$OLD_TAG" >/dev/null 2>&1; then
    IMAGE_API="$IMAGE_API" IMAGE_WEB="$IMAGE_WEB" TAG="$OLD_TAG" DATA_DIR="$DATA" \
      docker compose -p aws-quiz -f "$SRC_DIR/docker-compose.yml" up -d >/dev/null 2>&1
    log "已回滚到 $OLD_TAG"
    echo "$OLD_TAG" > "$CURRENT"
  else
    : > "$CURRENT"
  fi
  exit 1
fi

# 5) 记录版本状态
echo "$TAG" > "$CURRENT"
[ -n "$OLD_TAG" ] && echo "$OLD_TAG" > "$PREVIOUS" || : > "$PREVIOUS"

# 6) 清理（保留最近 3 份源码 + 最近 3 个版本镜像，其余回收磁盘）
ls -1dt "$SRCROOT"/*/ 2>/dev/null | tail -n +4 | xargs -r rm -rf
docker image prune -f >/dev/null 2>&1 || true

log "部署成功: $TAG 运行中 (compose 双容器), 回滚目标=$OLD_TAG"
curl -fsS "http://127.0.0.1/health" || true
echo
curl -fsS "http://127.0.0.1/api/meta" || true
