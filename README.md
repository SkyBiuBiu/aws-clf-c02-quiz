# AWS CLF-C02 在线备考系统

基于 AWS Certified Cloud Practitioner (CLF-C02) 中文题库的在线备考网站，收录 **719 道题**（632 单选 + 87 多选），术语已修正为官方英文名。前后端分离架构：Vue 3 静态前端由 nginx 托管并反向代理 API，FastAPI 提供纯 API 服务，docker compose 编排，SQLite 持久化答题数据。

## 功能

- **题库浏览**：分页 / 关键词搜索 / 按作答状态筛选 / 按 CLF-C02 四大考域筛选
- **在线答题**：单选、多选提交判分，即时反馈对错、正确答案与解析
- **模拟考试**（首页）：
  - 快捷入口：真实考试（65 题 · 90 分钟 · 考试模式 · 乱序）/ 顺序刷题（全量 719 题 · 练习模式 · 按题号顺序）/ 快速练手（20 题），点击弹二次确认后开始
  - 自定义组卷：题量（全量 719 / 20 / 50 / 65 / 100 / 自定义）、题目范围（全部 / 仅未做过 / 仅做错过未掌握）、考域、时长（不限时 / 30 / 60 / 90 / 自定义）、模式（考试 / 练习）、出题顺序（乱序 / 顺序）
  - 考试模式：交卷后统一出分；练习模式：单选点选即判分，答对 0.6 秒自动进下一题（可关），答错就地展开解析，多选选出全部项后点「确认答案」判分，不会的题可点「查看解析」（按未作答计）
  - 答题辅助：标记本题（答题卡紫点）、键盘快捷键（A–E / 1–5 选择、← → 切题、Enter 下一题/确认、M 标记）；退出时可三选一：按当前作答交卷 / 放弃并退出（试卷作废不计成绩）/ 继续答题
  - 左侧粘性答题卡（全量题按每 50 题分段折叠）、限时倒计时到点自动交卷、刷新不回血（服务端绝对时间）；未交卷试卷刷新/关闭后可恢复继续作答，恢复后已判分的练习题自动回填对错
  - 成绩单（得分、用时、通过判定 ≥70%）、逐题回顾（仅看错题）、考试历史（分页、可删除单次或清空，连带清理其答题记录；未交卷/已放弃试卷不进历史）
- **错题本**：自动归集最近一次作答错误的题目，回答正确后自动移出；按考试领域筛选、一键重练（练习模式，覆盖未完成试卷前会确认）、标记已掌握（15 秒内可撤销）、清空错题本（按当前筛选范围标记为已掌握，不删除答题记录，15 秒内可撤销）
- **题库**：分页 / 关键词 / 状态 / 考域筛选同步到 URL（进详情返回不丢页码与筛选）；题目详情与练习模式交互一致（单选点选即判、多选确认、就地解析），支持「下一题」连续刷题
- **答题记录**：历史列表与正确率统计，按模式 / 结果筛选、勾选批量删除、按类型清空（默认仅练习记录，清空前展示实际条数），按匿名设备 ID 隔离
- **界面**：Arco Design Vue 组件库 + 桌面 / 移动响应式布局

## 技术栈

| 层 | 选型 |
|---|---|
| 前端 | Vue 3 + Vite 6 + vue-router + Arco Design Vue |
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
| POST | `/api/exam/create` | 组卷 `{device_id, count, domain, mode, limit_min, order(random\|seq), only(all\|unanswered\|wrong), seqs?}` |
| POST | `/api/exam/submit` | 交卷判分 `{exam_id, device_id, answers}` |
| GET | `/api/exam/{exam_id}/paper?device_id` | 取回未交卷试卷（刷新恢复） |
| GET | `/api/exams?device_id&page&size` | 考试历史（仅已交卷） |
| GET | `/api/exams/{exam_id}?device_id` | 考试详情（未交卷返回 400） |
| DELETE | `/api/exams/{exam_id}?device_id` | 删除单次考试（连带其答题记录；也可作废未交卷试卷） |
| POST | `/api/exams/clear` | 清空考试历史 `{device_id}` |
| GET | `/api/wrong?device_id&domain&page&size` | 错题本（支持考试领域筛选） |
| POST | `/api/wrong/clear` | 清空错题本 `{device_id, domain?}`（标记为已掌握，不删记录） |
| POST | `/api/wrong/restore` | 撤销清空 `{device_id, seqs}` |
| POST | `/api/wrong/master` | 标记已掌握 |
| POST | `/api/wrong/unmaster` | 取消掌握 |
| GET | `/api/records?device_id&page&size&mode&result` | 答题记录 |
| POST | `/api/records/delete` | 批量删除记录 `{device_id, ids}` |
| POST | `/api/records/clear` | 清空记录 `{device_id, scope: all\|exam\|practice}` |
| GET | `/api/stats?device_id` | 学习统计 |
