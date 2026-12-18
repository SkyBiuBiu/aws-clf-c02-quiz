# AWS CLF-C02 刷题系统

基于 AWS Certified Cloud Practitioner (CLF-C02) 中文题库的在线刷题网站，收录 **719 道题**（632 单选 + 87 多选），术语已修正为官方英文名。前后端分离架构：Vue 3 静态前端由 nginx 托管并反向代理 API，FastAPI 提供纯 API 服务，docker compose 编排，SQLite 持久化答题数据。

## 功能

- **题库浏览**：分页 / 关键词搜索 / 按作答状态筛选 / 按 CLF-C02 四大考域筛选
- **在线答题**：单选、多选提交判分，即时反馈对错、正确答案与解析
- **模拟考试**：
  - 范围：全量 719 题 / 20 / 50 / 65 题 / 100 题 / 自定义题数
  - 时间：不限时 / 30 / 60 / 90 分钟 / 自定义时长（倒计时，到点自动交卷）
  - 模式：考试模式（交卷后统一出分） / 练习模式（每题即时反馈）
  - 答题卡、成绩单（得分、用时、通过判定）、逐题回顾与解析、考试历史
- **错题本**：自动归集最近一次答错的题，答对自动移出；支持按考域筛选、一键重练、标记已掌握
- **答题记录**：历史列表与正确率统计，按匿名设备 ID 隔离

## 技术栈

| 层 | 选型 |
|---|---|
| 前端 | Vue 3 + Vite 6 + vue-router |
| 后端 | Python 3.12 + FastAPI + SQLite |
| 网关 | nginx（静态托管 + gzip + `/api` 反代） |
| 编排 | docker compose（`web` + `api` 双容器） |
| 镜像仓库 | GHCR（`*-api` / `*-web` 两个镜像） |
| CI/CD | GitHub Actions |

## 架构

```
浏览器 → nginx:80 (web)
          ├─ /assets/*  → 静态文件（Vue dist，长缓存）
          ├─ /api/*     → 反代 http://api:8000 (FastAPI)
          ├─ /health    → nginx 200
          └─ /*         → SPA fallback → index.html

api (FastAPI:8000) → SQLite 数据卷
```

## 考域分布

`backend/tag_domains.py` 用关键词加权规则给 719 题打 CLF-C02 四大考域标签（可复现）：

| 域 | 名称 | 题数 |
|---|---|---|
| D1 | 云概念 Cloud Concepts | 86 |
| D2 | 安全与合规 Security & Compliance | 259 |
| D3 | 云技术与服务 Cloud Technology & Services | 290 |
| D4 | 计费、定价与支持 Billing, Pricing & Support | 84 |

## 本地开发

```bash
# 前端
cd frontend && npm install && npm run build

# 后端（纯 API）
cd backend && pip install -r requirements.txt
uvicorn main:app --host 127.0.0.1 --port 8000
```

Docker 全栈：

```bash
docker compose up -d --build
curl http://127.0.0.1/health
```

## CI/CD

| 触发方式 | 说明 |
|---|---|
| push 到 `main` | 自动构建、发布并部署，版本号 `v1.0.<run_number>` |
| push tag `v*` | 指定版本发布 |
| `workflow_dispatch` | 手动触发，可填 `rollback_tag` 回滚到指定版本 |

流水线：构建 api/web 双镜像 → 推送 GHCR（版本存档）→ 生成 GitHub Release → 通过 SSH 在目标服务器本地 `docker compose build` 并 `up -d` → 健康检查 → 失败自动回滚。

> 采用服务器本地构建而非拉取 GHCR：国内服务器拉取大镜像层极慢，源码包与依赖源可达，因此 GHCR 仅作版本存档。

### 部署所需 Secrets（在仓库 Settings → Secrets → Actions 配置）

| Secret | 说明 |
|---|---|
| `DEPLOY_HOST` | 目标服务器地址 |
| `DEPLOY_PORT` | SSH 端口 |
| `DEPLOY_USER` | SSH 用户 |
| `DEPLOY_KEY` | 专用 SSH 私钥（ed25519） |
| `GITHUB_TOKEN` | 内置，无需手动配置（推 GHCR / 建 Release） |

### 回滚

- 自动：健康检查失败时自动切回上一版本镜像
- 手动：Actions → Run workflow → 填 `rollback_tag` 指定版本
- 数据卷独立于容器，回滚不丢答题记录

## API

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | 健康检查 |
| GET | `/api/meta` | 题库统计（总数 / 单选 / 多选 / 考域分布） |
| GET | `/api/domains` | 四大考域及题数 |
| GET | `/api/questions?page&size&keyword&status&domain&device_id` | 题目列表 |
| GET | `/api/questions/{seq}?device_id` | 题目详情（不含答案） |
| POST | `/api/submit` | 单题提交判分 `{device_id, seq, answer, mode}` |
| POST | `/api/check` | 练习模式即时判分（不落库） |
| POST | `/api/exam/create` | 组卷 `{device_id, count, domain, mode, limit_min, seqs?}` |
| POST | `/api/exam/submit` | 交卷判分 `{exam_id, device_id, answers}` |
| GET | `/api/exams?device_id` | 考试历史 |
| GET | `/api/exams/{exam_id}?device_id` | 考试详情 |
| GET | `/api/wrong?device_id&domain&page&size` | 错题本 |
| POST | `/api/wrong/master` | 标记已掌握 |
| POST | `/api/wrong/unmaster` | 取消掌握 |
| GET | `/api/records?device_id&page&size` | 答题记录 |
| GET | `/api/stats?device_id` | 学习统计 |
