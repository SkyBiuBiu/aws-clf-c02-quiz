# AWS CLF-C02 刷题系统

基于 AWS CLF-C02 中文题库（719 题，术语已修正为官方英文名）的在线刷题网站。
**前后端分离部署**：前端 Vue 3 静态产物由 nginx 托管并反代 `/api`，后端 FastAPI 纯 API 服务，docker compose 编排、数据卷持久化 SQLite。

## 功能

- **题库浏览**：分页 / 关键词搜索 / 按作答状态 / 按 CLF-C02 四大考域筛选，单选多选标识
- **题目详情**：题干 + 选项 + 上次作答提示 + 考域标签
- **在线答题**：单选/多选提交判分，即时反馈对错 + 正确答案 + 解析
- **模拟考试**：
  - 题目范围：全量 719 题 / 20 / 50 / 65 题（真实考试题量）/ 100 题 / 自定义题数
  - 时间限制：不限时 / 30 / 60 / 90 分钟（真实考试时长）/ 自定义分钟数
  - 模式：**考试模式**（交卷后统一出分）/ **练习模式**（每题即反馈）
  - 答题卡、倒计时（到点自动交卷）、成绩单（得分、用时、≥70% 通过判定）、每题回顾与解析
  - 考试历史记录可回看
- **错题本**：自动归集最近一次答错的题（答对自动移出），支持按考域筛选、错题重练（一键组卷）、标记已掌握
- **答题记录**：历史列表 + 正确率统计，按匿名 `device_id` 隔离

## 技术栈

| 层 | 选型 |
|---|---|
| 前端 | Vue 3 + Vite 6 + vue-router |
| 后端 | Python 3.12 + FastAPI + SQLite |
| 网关 | nginx 1.27-alpine（静态托管 + gzip + `/api` 反代） |
| 编排 | docker compose（`web` + `api` 双容器 + 私有 bridge 网络） |
| 镜像 | `*-api`、`*-web` 两个镜像，多阶段构建 |
| 仓库 | GHCR (`ghcr.io/skybiubiu/aws-clf-c02-quiz-api` / `-web`) |
| CI/CD | GitHub Actions |

## 架构

```
浏览器 → nginx:80 (web 容器)
          ├─ /assets/*  → 静态文件（Vue dist，30d 强缓存）
          ├─ /api/*     → 反代 http://api:8000（FastAPI）
          ├─ /health    → nginx 200（健康探针）
          └─ /*         → SPA fallback → index.html

api 容器 (FastAPI:8000) → /app/data/quiz.db（宿主机 /opt/aws-quiz/data 数据卷）
```

## 本地开发

```bash
# 前端
cd frontend && npm install && npm run build

# 后端（纯 API，不再托管静态页）
cd backend && pip install -r requirements.txt
uvicorn main:app --host 127.0.0.1 --port 8000
```

本地起 compose 全栈（需 Docker）：

```bash
docker compose up -d --build
curl http://127.0.0.1:80/health
```

## 题库考域打标

`backend/tag_domains.py` 用关键词加权规则给 719 题打 CLF-C02 四大考域标签（可复现）：

| 域 | 名称 | 题数 |
|---|---|---|
| D1 | 云概念 Cloud Concepts | 86 |
| D2 | 安全与合规 Security & Compliance | 259 |
| D3 | 云技术与服务 Cloud Technology & Services | 290 |
| D4 | 计费、定价与支持 Billing, Pricing & Support | 84 |

重新生成：`cd backend && python tag_domains.py`（覆盖 `questions.json` 的 `domain` 字段）。

## CI/CD 流程

### 触发条件

| 触发方式 | 说明 | 版本 tag |
|---|---|---|
| `push` 到 `main` | 代码更新自动发布 | `v1.0.<run_number>` |
| `push tag v*` | 手动打版本 tag 发布 | tag 名本身 |
| `workflow_dispatch` | 手动触发，可填 `rollback_tag` 回滚到指定版本 | 指定 tag |

### 流水线阶段

```
push/tag/手动 → 构建 api/web 双镜像 → 推 GHCR（版本存档，3 tag）
             → 生成 GitHub Release
             → SSH 到服务器：下载该 tag 源码 → docker compose build（本地）
             → docker compose up -d → 健康检查 → 失败自动回滚
```

> **为什么本地构建**：国内服务器拉取 GHCR 大镜像时 blob 下载会被限流（实测单层 16 分钟仍未完成），
> 而 github codeload（源码包 ~150KB）、pip（阿里云源）、npm（npmmirror）均可达，基础镜像走国内加速器。
> 因此部署改为「服务器下载源码 + 本地 compose build」，GHCR 仅作版本存档，不依赖其拉取。

镜像 tag 策略：版本号 tag + `sha-<commit>` + `latest`。

### GitHub Secrets（Settings → Secrets → Actions）

| Secret | 值 | 说明 |
|---|---|---|
| `DEPLOY_HOST` | `103.236.82.117` | 服务器 IP |
| `DEPLOY_PORT` | `51953` | SSH 端口 |
| `DEPLOY_USER` | `root` | SSH 用户 |
| `DEPLOY_KEY` | Deploy Key 私钥全文 | 服务器免密登录私钥（ed25519） |
| `GITHUB_TOKEN` | 内置，无需手动配 | 推 GHCR + 建 Release（permissions 已声明） |

> 私钥不入库、不打印；仅存 GitHub Secrets。服务器 `~/.ssh/authorized_keys` 已注入对应公钥。

### 部署验证

- 容器内 `HEALTHCHECK`：api `GET :8000/health`、web `GET :80/health`
- 部署脚本健康检查：最多 60s 轮询 `http://127.0.0.1/health` + `/api/meta`，通过才切流
- 流水线末尾验证：容器状态 + `/health` + `/api/meta` + `/api/domains`
- 公网访问：`http://103.236.82.117:8000`（出口将 8000 映射到服务器 80）

### 回滚方案

1. **自动回滚**：健康检查失败 → `docker compose down` → 用 `previous` 里的旧 tag 镜像 `docker compose up -d` → 写回 `current`
2. **手动回滚**：GitHub Actions → Run workflow → 填 `rollback_tag`（如 `v1.0.8`）→ 拉取该 tag 源码重新部署
3. **服务器直操作**：`bash /opt/aws-quiz/src/<tag>/deploy-local.sh <tag>`（含健康检查与回滚）
4. 数据卷 `/opt/aws-quiz/data` 独立于容器，回滚不丢答题记录
5. 状态文件：`/opt/aws-quiz/current`（当前 tag）、`/opt/aws-quiz/previous`（回滚目标）、`/opt/aws-quiz/deploy.log`

## API

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | 健康检查（nginx 层） |
| GET | `/api/meta` | 题库统计（总数 / 单选 / 多选 / 考域分布） |
| GET | `/api/domains` | 四大考域及题数 |
| GET | `/api/questions?page&size&keyword&status&domain&device_id` | 题目列表（支持考域筛选） |
| GET | `/api/questions/{seq}?device_id` | 题目详情（不含答案） |
| POST | `/api/submit` | 单题提交 `{device_id, seq, answer, mode}` |
| POST | `/api/check` | 练习模式即时判分（不落库）`{device_id, seq, answer}` |
| POST | `/api/exam/create` | 组卷 `{device_id, count, domain, mode, limit_min, seqs?}`，`count=0` 为全量 |
| POST | `/api/exam/submit` | 交卷判分 `{exam_id, device_id, answers:[{seq,answer}]}` |
| GET | `/api/exams?device_id` | 考试历史 |
| GET | `/api/exams/{exam_id}?device_id` | 某次考试详情（含题干解析） |
| GET | `/api/wrong?device_id&domain&page&size` | 错题本（最近一次答错、排除已掌握） |
| POST | `/api/wrong/master` | 标记已掌握 `{device_id, seq}` |
| POST | `/api/wrong/unmaster` | 取消掌握 `{device_id, seq}` |
| GET | `/api/records?device_id&page&size` | 答题记录 |
| GET | `/api/stats?device_id` | 学习统计（含难题数/考试数/已掌握数） |
