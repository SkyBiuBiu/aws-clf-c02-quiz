# AWS CLF-C02 刷题系统

基于 AWS CLF-C02 中文题库（719 题，术语已修正为官方英文名）的在线刷题网站。前端 Vue 3 + Vite，后端 FastAPI + SQLite，单容器部署，GitHub Actions 全自动 CI/CD 到 `103.236.82.117:51953`。

## 功能

- **题目列表**：分页 / 关键词搜索 / 按作答状态筛选（未答/答对/答错），单选多选标识
- **题目详情**：题干 + 选项 + 上次作答提示
- **在线答题/提交**：单选/多选判分，即时反馈对错
- **结果反馈**：正确答案 + 解析（原始资料无解析的题标注"未提供"）
- **答题记录**：历史列表 + 正确率统计，按匿名 `device_id` 隔离

## 技术栈

| 层 | 选型 |
|---|---|
| 前端 | Vue 3 + Vite 6 + vue-router |
| 后端 | Python 3.12 + FastAPI + SQLite |
| 镜像 | 多阶段构建 → 单镜像（Node 构建前端 → Python 承载） |
| 仓库 | GHCR (`ghcr.io/skybiubiu/aws-clf-c02-quiz`) |
| CI/CD | GitHub Actions |

## 本地开发

```bash
cd frontend && npm install && npm run build
cd ../backend
pip install -r requirements.txt
cp -r ../frontend/dist/. ./static/     # 本地需手动把前端产物放到 static/
uvicorn main:app --host 127.0.0.1 --port 8000
```

访问 `http://127.0.0.1:8000`。数据默认写在 `data/quiz.db`（可用 `DB_PATH` 环境变量覆盖）。

## CI/CD 流程

### 触发条件

| 触发方式 | 说明 | 版本 tag |
|---|---|---|
| `push` 到 `main` | 代码更新自动发布 | `v1.0.<run_number>` |
| `push tag v*` | 手动打版本 tag 发布 | tag 名本身 |
| `workflow_dispatch` | 手动触发，可填 `rollback_tag` 回滚到指定版本 | 指定 tag |

### 流水线阶段

```
push/tag/手动 → 构建镜像(多阶段) → 推 GHCR(3 个 tag, 版本存档)
             → 生成 GitHub Release
             → SSH 到服务器：下载该 tag 源码 → docker build 本地构建
             → 切流 → 健康检查 → 失败自动回滚
```

> **为什么本地构建**：国内服务器拉取 GHCR 大镜像时 blob 下载会被限流（实测单层 16 分钟仍未完成），
> 而 github codeload（源码包 ~150KB）、pip、npm 均可达，基础镜像可走国内加速器。
> 因此部署改为「服务器下载源码 + 本地 build」，GHCR 仅作为版本存档，不依赖其拉取。

镜像 tag 策略：版本号 tag + `sha-<commit>` + `latest`。

### GitHub Secrets（需在仓库 Settings → Secrets → Actions 配置）

| Secret | 值 | 说明 |
|---|---|---|
| `DEPLOY_HOST` | `103.236.82.117` | 服务器 IP |
| `DEPLOY_PORT` | `51953` | SSH 端口 |
| `DEPLOY_USER` | `root` | SSH 用户 |
| `DEPLOY_KEY` | Deploy Key 私钥全文 | 服务器免密登录私钥（ed25519） |
| `GITHUB_TOKEN` | 内置，无需手动配 | 推 GHCR + 建 Release（permissions 已声明） |

> 私钥不入库、不打印；仅存 GitHub Secrets。服务器 `~/.ssh/authorized_keys` 已注入对应公钥。

### 部署验证

- 容器内 `HEALTHCHECK`：`GET /health`
- 部署脚本健康检查：最多 30s 轮询 `/health`，通过才切流
- 流水线末尾外网验证：`curl http://<DEPLOY_HOST>/health` + `/api/meta`

### 回滚方案

1. **自动回滚**：新容器健康检查失败 → 删除新容器 → 用 `current` 里记录的上一 tag 重启 → 写回 `current`
2. **手动回滚**：GitHub Actions → Run workflow → 填 `rollback_tag`（如 `v1.0.3`）→ 拉取该 tag 重新部署
3. **服务器直操作**：`bash /opt/aws-quiz/deploy-local.sh <tag>`（本地构建脚本，含同样的健康检查与回滚；源码包随仓库提供）
4. 数据卷 `/opt/aws-quiz/data` 独立于容器，回滚不丢答题记录
5. 状态文件：`/opt/aws-quiz/current`（当前 tag）、`/opt/aws-quiz/previous`（回滚目标）、`/opt/aws-quiz/deploy.log`（部署日志）

## API

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | 健康检查 |
| GET | `/api/meta` | 题库统计（总数/单选/多选） |
| GET | `/api/questions?page&size&keyword&status&device_id` | 题目列表 |
| GET | `/api/questions/{seq}?device_id` | 题目详情（不含答案） |
| POST | `/api/submit` | 提交答案 `{device_id, seq, answer}` |
| GET | `/api/records?device_id&page&size` | 答题记录 |
| GET | `/api/stats?device_id` | 学习统计 |
