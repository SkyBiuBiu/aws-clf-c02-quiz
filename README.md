# AWS 认证在线备考系统（CLF-C02 / SOA-C03）

> 面向 **AWS Certified Cloud Practitioner（CLF-C02）** 与 **AWS Certified CloudOps Engineer - Associate（SOA-C03）** 中文考试的在线刷题与模拟备考网站。内置两套题库：CLF-C02 **719 题**（632 单选 + 87 多选）、SOA-C03 **373 题**（343 单选 + 30 多选，含六选项多选题与 8 张题图），顶栏下拉即可切换题库，两库的答题记录 / 错题本 / 考试历史按题库完全隔离。支持模拟考试、顺序/随机练习、背题模式、错题本与答题记录，免登录、开箱即用。

[![Build, Release & Deploy](https://github.com/SkyBiuBiu/aws-clf-c02-quiz/actions/workflows/deploy.yml/badge.svg)](https://github.com/SkyBiuBiu/aws-clf-c02-quiz/actions/workflows/deploy.yml)
[![GitHub release](https://img.shields.io/github/v/release/SkyBiuBiu/aws-clf-c02-quiz)](https://github.com/SkyBiuBiu/aws-clf-c02-quiz/releases)
[![Vue 3](https://img.shields.io/badge/frontend-Vue%203-42b883)](https://vuejs.org/)
[![FastAPI](https://img.shields.io/badge/backend-FastAPI-009688)](https://fastapi.tiangolo.com/)

---

## 目录

- [项目概述](#项目概述)
- [核心功能](#核心功能)
- [主要特色](#主要特色)
- [适用场景](#适用场景)
- [界面预览](#界面预览)
- [技术栈](#技术栈)
- [系统架构](#系统架构)
- [目录结构](#目录结构)
- [安装与运行](#安装与运行)
- [基本使用](#基本使用)
- [考域分布](#考域分布)
- [API 概览](#api-概览)
- [CI/CD 与部署](#cicd-与部署)
- [贡献与许可](#贡献与许可)

---

## 项目概述

本项目把一份 CLF-C02 中文题库整理成可持续维护的在线备考网站，目标是让考生用接近真实考试的方式练习，并按考域、错题、答题记录有针对性地复习。

- **数据**：双题库。CLF-C02 719 题覆盖 4 大考域；SOA-C03 373 题覆盖 5 大考域（含 3 道 6 选项多选题与 4 道题的 8 张题图）。两库题干、选项、解析均经术语校订；SOA-C03 由 246 题新版与已发版 219 题合并去重生成（`backend/tools/merge_soa_bank.py` 可复现，考域归类沿用 `build_soa_bank.py`）。
- **多题库**：`backend/banks/registry.py` 注册各认证题库（元信息、考域、权重、考试事实与数据文件），后端按请求参数 `bank`（默认 `clf-c02`）路由到对应题库；新增题库只需登记一条配置并把 JSON 放入 `backend/banks/`。
- **架构**：前后端分离。Vue 3 静态前端由 nginx 托管并反向代理 API，FastAPI 提供纯 API 服务，SQLite 持久化答题数据，docker compose 编排双容器。
- **体验**：无需注册登录，以匿名设备 ID 隔离数据；桌面与移动端自适应，移动端做题支持卡片式左右滑动切题。

## 核心功能

### 多题库切换（顶栏下拉）

- 顶栏右侧下拉在 `AWS CLF-C02`（719 题）与 `AWS SOA-C03`（373 题）之间切换；选择持久化在 `localStorage`，并同步到 URL `?bank=soa-c03`（可直达/分享）。
- 切换即整页刷新重新加载当前题库：若存在进行中试卷会二次确认，确认后清理本地进行中试卷与离线分片缓存（等待 IndexedDB 删除事务提交后再刷新），页面淡出过渡后加载新题库。
- **数据完全隔离**：`records`、`exams`、`mastered` 三表均带 `bank_id`，答题记录、错题本、已掌握、考试历史、统计均按题库独立；同一设备身份跨库共用（匿名设备凭证不变）。
- 页面文案随题库动态切换：标题、题量、考纲权重（CLF 4 域 / SOA 5 域）、考试事实（CLF 65 题 90 分钟 700 分 / SOA 65 题 130 分钟 720 分）、默认组卷题量与时长。
- **首帧即当前题库，切库不闪旧内容**：`/api/banks` 下发全部题库的完整元信息（字段与 `/api/meta` 对齐：名称、题量、单多选统计、考域明细、权重、考试事实、官方题量/时长），前端 `metaStore.js` 将清单同步缓存到 `localStorage`（`aws_quiz_banks_v2`）并在后台校验更新；切库 reload 后首帧直接由快照渲染，不再经过任何写死的兜底文案。首次访问尚无快照时显示中性骨架（不含任何题库数值/名称）。
- **零写死**：前端不硬编码任何题库 ID、名称、题数、权重、分值、时长或默认题库——下拉选项与默认题库取自服务端 `default` / `items`，题量与时长选项（标准考试题量/时长标注）、默认组卷参数、详情页最大题号均由元信息生成；新增题库前端无需改动。

### 模拟考试（首页）

- **快捷入口**：真实考试（按当前题库官方题量/时长：CLF 65 题 90 分钟，SOA 65 题 130 分钟 · 乱序）、顺序刷题（当前题库全量 · 练习模式）、快速练手（20 题）、背题模式（直接展示正确选项与完整解析），点击后二次确认开始。
- **自定义组卷**：题量（全量 / 20 / 50 / 65 / 100 / 自定义）、题目范围（全部 / 仅未做过 / 仅做错过未掌握）、考域、时长（不限时 / 30 / 60 / 90 / 自定义）、模式（考试 / 练习）、出题顺序（乱序 / 顺序）。
- **两种作答模式**：
  - *考试模式*：交卷后统一出分。
  - *练习模式*：单选点选即判分，答对 0.6 秒自动进入下一题（可关），答错就地展开解析；多选选出全部项后点「确认答案」判分；不会的题可「查看解析」（按未作答计）。
- **背题模式**：跳过作答，逐题直接展示正确选项与完整解析，按题推进并记录已看进度；不计分、不写入答题记录。
- **答题辅助**：标记本题（答题卡紫点）、键盘快捷键（A–F / 1–6 选择，兼容 3–6 个选项、← → 切题、Enter 下一题/确认、M 标记）、移动端左右滑动切题；退出时三选一——按当前作答交卷 / 放弃并退出（试卷作废不计成绩）/ 继续答题。
- **考试辅助**：左侧粘性答题卡（全量题按每 50 题分段折叠）、限时倒计时到点自动交卷、刷新不回血（服务端绝对时间）；未交卷试卷刷新/关闭后可恢复继续作答，恢复后已判分的练习题自动回填对错。
- **考后回顾**：成绩单（得分、用时、通过判定 ≥70%）、逐题回顾（仅看错题）、考试历史（分页、可删除单次或清空）。

### 题库浏览

- 分页 / 关键词搜索 / 按作答状态筛选 / 按四大考域筛选。
- 筛选条件同步到 URL，进详情返回不丢页码与筛选。
- 题目详情与练习模式交互一致（单选点选即判、多选确认、就地解析），支持「下一题」连续刷题。

### 错题本

- 自动归集最近一次作答错误的题目，回答正确后自动移出。
- 按考域筛选、一键重练（练习模式，覆盖未完成试卷前会确认）。
- 标记已掌握（15 秒内可撤销）、清空错题本（按当前筛选范围标记已掌握，不删除答题记录，15 秒内可撤销）。

### 答题记录与统计

- 历史列表与正确率统计，按模式 / 结果筛选、勾选批量删除、按类型清空（默认仅练习记录，清空前展示实际条数）。
- 按匿名设备 ID 隔离，互不干扰。

## 主要特色

- **官方术语校订**：全库题干、选项、解析统一为 AWS 官方中文表述（如「代入角色」「竞价型实例」「责任共担模型」「VPC 端点」等），并通过独立脚本可复现地维护。
- **双题库 · 考域标签**：CLF-C02 用关键词加权规则打 4 大考域标签；SOA-C03 按官方 5 大内容领域分类（PDF 显式章节标记优先，其余关键词加权，可复现），可按考域组卷与筛选。
- **多题库数据隔离**：同一设备在两个题库下的记录、错题本、已掌握与考试历史互不串扰；旧库自动迁移，历史数据归入 `clf-c02` 零丢失。
- **免登录、数据隔离**：无需注册，浏览器本地生成匿名设备 ID 隔离个人数据；进行中试卷暂存于 localStorage，刷新可恢复。
- **接近真实考试**：限时、乱序、答题卡、快捷键、交卷出分、通过判定与自动交卷，还原考试节奏。
- **移动端友好**：响应式布局；做题界面在手机上改为卡片式左右滑动切题，配合速度继承的弹簧动画，手感自然，题干仍可正常上下滚动。
- **背题模式**：面向快速过题与复习，直接展示答案与解析，不计分不落记录。
- **可复现的题库维护**：题库文本修正、术语校订、解析风格重写均有独立脚本与校验脚本，变更可追溯。

## 适用场景

- 备考 AWS CLF-C02 认证，需要按真实考试节奏进行模拟训练。
- 希望按考域或错题薄弱项进行针对性复习。
- 利用碎片时间在手机上刷题，偏好卡片式滑动的轻量交互。
- 希望快速浏览题目与标准解析、不计分地「背题」。
- 教学或自学场景中，需要一个免登录、部署简单、数据本地化的刷题站点。

## 界面预览

以下截图均来自**线上真实页面**，覆盖 PC 与移动端双端；图片存放于 `docs/screenshots/`。

### PC 端

| 模拟考试首页 | 做题界面 |
|:---:|:---:|
| ![模拟考试首页（PC）](docs/screenshots/home-desktop.png) | ![做题界面（PC）](docs/screenshots/exam-desktop.png) |
| 认证信息、考纲权重卡片、快捷入口与自定义组卷 | 粘性答题卡、题干选项、倒计时、快捷键提示 |

| 题库列表 | 错题本 | 答题记录 |
|:---:|:---:|:---:|
| ![题库列表（PC）](docs/screenshots/questions-desktop.png) | ![错题本（PC）](docs/screenshots/wrongbook-desktop.png) | ![答题记录（PC）](docs/screenshots/records-desktop.png) |

### 移动端

| 模拟考试首页 | 做题界面（卡片式左右滑动） |
|:---:|:---:|
| ![模拟考试首页（移动端）](docs/screenshots/home-mobile.png) | ![做题界面（移动端）](docs/screenshots/exam-mobile.png) |
| 响应式布局、考纲权重卡片 | 整屏卡片、左右滑动切题、SVG 图标按钮 |

| 题库列表 |
|:---:|
| ![题库列表（移动端）](docs/screenshots/questions-mobile.png) |

## 技术栈

| 层 | 选型 |
|---|---|
| 前端 | Vue 3 + Vite 6 + vue-router + Arco Design Vue |
| 后端 | Python 3.12 + FastAPI + SQLite |
| 网关 | nginx（静态托管 + gzip + `/api` 反向代理） |
| 编排 | docker compose（`web` + `api` 双容器） |
| 镜像仓库 | GHCR（`*-api` / `*-web` 两个镜像，仅作版本存档） |
| CI/CD | GitHub Actions |

## 系统架构

```
浏览器 → nginx:80 (web)
          ├─ /assets/*  → 静态文件（Vue dist，长缓存）
          ├─ /api/*     → 反代 http://api:8000 (FastAPI)
          ├─ /health    → nginx 200
          └─ /*         → SPA fallback → index.html

api (FastAPI:8000) → SQLite 数据卷（/app/data/quiz.db）
```

## 目录结构

```
aws-clf-c02-quiz/
├── CHANGELOG.md              # 题库/版本变更记录
├── backend/                  # FastAPI 后端
│   ├── main.py               # FastAPI 应用装配入口（含 bank 上下文与设备凭证中间件）
│   ├── config.py             # 常量、答案规范化与题目序列化
│   ├── bank_ctx.py           # 请求级当前题库上下文（ContextVar）
│   ├── banks/                # 题库注册表与数据文件
│   │   ├── registry.py       # 题库声明（元信息/考域/权重/考试事实/数据文件）
│   │   └── soa-c03.json      # SOA-C03 373 题（5 大考域 S1–S5，含题图引用）
│   ├── db.py                 # SQLite 连接池、建表迁移（含 bank_id 迁移）与查询辅助
│   ├── models.py             # 请求体 Pydantic 模型
│   ├── routers/              # 按模块拆分的路由（questions/exams/wrong/records/meta）
│   ├── tests/                # pytest 自动化测试（CI 门禁）
│   ├── questions.json        # CLF-C02 719 题题库（默认题库数据文件）
│   ├── tag_domains.py        # 四大考域关键词加权打标规则
│   ├── requirements.txt      # Python 运行时依赖
│   ├── requirements-dev.txt  # 测试依赖
│   ├── static/index.html     # 后端静态兜底页
│   └── tools/                # 题库维护与校验脚本
│       ├── build_soa_bank.py # SOA-C03 题库转换与考域归类
│       └── merge_soa_bank.py # 246 题与 219 题合并去重（可复现）
│       ├── aws_terms.py      # AWS 术语表
│       ├── term_fixes.py     # 术语校订规则
│       ├── fix_questions.py  # 题库文本修正（入口）
│       ├── p0_patch.py       # P0 错漏修正数据
│       ├── style_rewrites.json  # 解析风格重写数据
│       └── validate_questions.py  # 题库校验
├── frontend/                 # Vue 3 前端
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js
│   └── src/
│       ├── main.js           # 应用入口与路由定义
│       ├── App.vue           # 布局 / 导航 / 页脚
│       ├── device.js         # 匿名设备 ID 与 apiFetch（自动注入 bank）
│       ├── bank.js           # 当前题库状态（localStorage + URL 同步）
│       ├── session.js        # 进行中试卷的本地暂存
│       ├── style.css         # 全局样式与响应式
│       ├── views/            # 页面
│       │   ├── Exam.vue      # 模拟考试首页
│       │   ├── Questions.vue # 题库列表
│       │   ├── QuestionDetail.vue # 题目详情
│       │   ├── WrongBook.vue # 错题本
│       │   └── Records.vue   # 答题记录
│       └── components/       # 组件
│           ├── ExamRunner.vue  # 做题核心（组卷/判分/滑动/动画）
│           ├── AnswerSheet.vue # 答题卡
│           └── ExplainBox.vue  # 解析展示
├── tools/loadtest/           # 压测工具（loadtest.py 压测脚本 / monitor.py 服务器资源采样）
├── docs/                     # 项目截图、压测报告与原始结果
├── .github/workflows/deploy.yml  # 构建/发布/部署流水线
├── data/quiz.db              # SQLite 数据库（本地运行生成）
├── Dockerfile.api / Dockerfile.web
├── docker-compose.yml        # 双容器编排
├── nginx.conf                # 网关配置
├── deploy-local.sh           # 服务器端本地构建部署脚本
└── README.md
```

## 安装与运行

### 环境要求

- Docker 与 Docker Compose（推荐，一条命令起全栈）；或
- Node.js + npm（前端）与 Python 3.12 + pip（后端）。

### 方式一：Docker Compose 全栈（推荐）

```bash
git clone https://github.com/SkyBiuBiu/aws-clf-c02-quiz.git
cd aws-clf-c02-quiz
docker compose up -d --build

# 验证服务
curl http://127.0.0.1/health
curl http://127.0.0.1/api/meta
```

启动后访问 `http://localhost/`。数据卷默认挂载到 `/opt/aws-quiz/data`（可通过 `DATA_DIR` 环境变量修改），答题记录独立于容器，重建容器不丢数据。

### 方式二：本地开发

```bash
# 前端（开发服务器）
cd frontend
npm install
npm run dev

# 前端（生产构建）
npm run build

# 后端（纯 API）
cd ../backend
pip install -r requirements.txt
uvicorn main:app --host 127.0.0.1 --port 8000

# 运行自动化测试（隔离临时数据库，不污染 data/quiz.db）
pip install -r requirements-dev.txt
python -m pytest tests/ -q
```

> 提示：本地前后端分离开发时，需将前端的 API 请求指向后端地址（生产环境由 nginx 统一反代 `/api`，无需额外配置）。构建产物位于 `frontend/dist/`。

### 压力测试（可选）

仓库内置零依赖压测脚本（Python 3.9+，无需安装第三方包），可用于评估部署后的吞吐上限与延迟拐点：

```bash
python3 tools/loadtest/loadtest.py --url http://127.0.0.1:8000 --scenario mixed \
  --stages 5,10,20,40 --duration 10 --json out.json --report out.md
```

支持 `mixed` / `static` / `read` / `check` / `write` / `exam` 六种场景，带错误率与 p95 护栏、健康探测中止及测试数据自动清理。**对线上压测前请先备份数据库并从低并发开始**。参数说明见 [`tools/loadtest/README.md`](tools/loadtest/README.md)，v1.0.20 线上实测结果与瓶颈分析见 [`docs/loadtest-report.md`](docs/loadtest-report.md)。

## 基本使用

0. **切换题库**：顶栏右侧下拉选择 `AWS CLF-C02` 或 `AWS SOA-C03`，页面自动刷新为对应题库；两库的答题记录、错题本、已掌握与考试历史互相独立。
1. **开始做题**：进入首页「模拟考试」，可选择快捷入口（真实考试 / 顺序刷题 / 快速练手 / 背题模式），或使用自定义组卷按需设置题量、范围、考域、时长、模式与顺序。
2. **作答与判分**：考试模式交卷后统一出分；练习模式单选点选即判、多选确认判分，答错就地展开解析，作答即逐题保存（离线时本地排队，联网自动补交），不会的题可查看解析（按未作答计，不计入错题本）；整卷与首屏按 20 题分片按需加载，已看分片本地缓存，后台空闲时渐进缓存整卷。
3. **辅助操作**：用答题卡跳题、标记本题；桌面端可用键盘快捷键，手机上可左右滑动切题；退出时选择交卷 / 放弃 / 继续。
4. **查看结果**：交卷后查看成绩单（得分、用时、是否通过）与逐题回顾（仅看错题），历史记录在首页可分页查看与管理。
5. **针对复习**：到「错题本」重练错题、标记已掌握，或在「已掌握」页签中取消掌握；已掌握或清空后再答错会自动回到错题本。到「题库」按关键词、状态（含已掌握）、考域检索题目；到「答题记录」查看正确率并管理记录。
6. **背题模式**：想快速过题时选择背题模式，直接阅读正确选项与完整解析，不计分、不落记录。

## 考域分布

**CLF-C02（`bank=clf-c02`，719 题）** — `backend/tag_domains.py` 用关键词加权规则打 4 大考域标签（可复现）：

| 域 | 名称 | 题数 | 官方权重 |
|---|---|---:|---:|
| D1 | 云概念 Cloud Concepts | 86 | 24% |
| D2 | 安全与合规 Security & Compliance | 259 | 30% |
| D3 | 云技术与服务 Cloud Technology & Services | 290 | 34% |
| D4 | 计费、定价与支持 Billing, Pricing & Support | 84 | 12% |

**SOA-C03（`bank=soa-c03`，373 题）** — 由 246 题新版与已发版 219 题跨译文去重合并（剔除 91 道同题及 1 道旧版内部重复），按官方 5 大内容领域归类：

| 域 | 名称 | 题数 | 官方权重 |
|---|---|---:|---:|
| S1 | 监控、日志记录、分析、修复和性能优化 | 86 | 22% |
| S2 | 可靠性和业务连续性 | 42 | 22% |
| S3 | 部署、预置和自动化 | 48 | 22% |
| S4 | 安全性与合规性 | 100 | 16% |
| S5 | 联网和内容分发 | 97 | 18% |

> 新版 246 题中的 Q59、Q65、Q77 原 PDF 无解析，如实保留；Q244、Q320、Q324 为 6 选项多选题（A–F）；Q1、Q97、Q180、Q237 含题图（共 8 张，Q180 的 A–D 四个选项均为图片），静态资源位于 `frontend/public/bank-images/soa-c03/`，由 `QuestionMedia.vue` 随题渲染。

## API 概览

> **多题库参数**：除 `/health`、`/api/banks` 外，所有接口均接受可选参数 `bank`（query 或 JSON body，默认 `clf-c02`，可选 `soa-c03`；非法值返回 `400`），数据按 `bank_id` 隔离。前端 `apiFetch` 会自动为每个请求注入当前题库。
>
> **静态元数据缓存**：`/api/banks`、`/api/meta`、`/api/domains` 带 `ETag` 与 `Cache-Control: public, max-age=0, must-revalidate`，内容未变时浏览器条件请求返回 `304`（空响应体）；前端首屏用 `publicFetch`（不等待设备认领）请求元信息，避免被 `/api/device/claim` 串行阻塞。
>
> **匿名设备凭证**：除 `/health`、`/api/banks`、`/api/meta`、`/api/domains`、`/api/device/claim` 外，其余 `/api/*` 接口需携带服务端签发的 `dq_device` HttpOnly Cookie（HMAC 签名），且请求中的 `device_id` 须与凭证绑定值一致，否则返回 `401/403`。前端通过 `POST /api/device/claim` 自动认领（传入 localStorage 中已有的 `device_id` 即可兼容老数据）。

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | 深度健康检查（各题库题数、数据库、版本） |
| GET | `/api/banks` | 公开题库清单：每个题库的完整元信息（与 `/api/meta` 字段对齐，另含 `default` 默认题库） |
| GET | `/api/meta?bank` | 当前题库统计（总数 / 单选 / 多选 / 考域分布 `domains` 与明细 `domain_list` / 权重 / 考试事实） |
| GET | `/api/domains?bank` | 当前题库考域及题数、权重 |
| POST | `/api/device/claim` | 签发/绑定匿名设备凭证 `{device_id?}`，设置 HttpOnly Cookie |
| GET | `/api/questions?page&size&keyword&status&domain&device_id` | 题目列表 |
| GET | `/api/questions/{seq}?device_id` | 题目详情（不含答案） |
| POST | `/api/submit` | 单题提交判分 `{device_id, seq, answer, mode}` |
| POST | `/api/check` | 练习模式即时判分（不落库） |
| POST | `/api/exam/create` | 组卷 `{device_id, count, domain, mode, limit_min, order(random\|seq), only(all\|unanswered\|wrong), seqs?}`；返回元数据、`seqs` 与首片 20 题 |
| GET | `/api/exam/{exam_id}/questions?device_id&offset&limit` | 按偏移分片取题（练习/背题含答案解析，考试模式不含），支持离线缓存与相邻预取 |
| POST | `/api/exam/answer` | 练习模式逐题落库（幂等）`{exam_id, device_id, seq, answer, viewed_explain?}`；查看解析不计错题 |
| POST | `/api/exam/submit` | 交卷判分 `{exam_id, device_id, answers}`（幂等对账；未作答只计 0 分、不进错题本） |
| GET | `/api/exam/{exam_id}/paper?device_id` | 取回未交卷试卷（刷新恢复；元数据 + seqs + 首片题目） |
| GET | `/api/exams?device_id&page&size` | 考试历史（仅已交卷） |
| GET | `/api/exams/{exam_id}?device_id` | 考试详情（未交卷返回 400） |
| DELETE | `/api/exams/{exam_id}?device_id` | 删除单次考试（连带其答题记录；也可作废未交卷试卷） |
| POST | `/api/exams/clear` | 清空考试历史 `{device_id}` |
| GET | `/api/wrong?device_id&domain&page&size` | 错题本（最近答错且未掌握；支持考域筛选） |
| GET | `/api/wrong/mastered?device_id&domain&page&size` | 已掌握列表（可取消掌握重新纳入错题本） |
| POST | `/api/wrong/clear` | 清空错题本 `{device_id, domain?}`（标记为已掌握，不删记录） |
| POST | `/api/wrong/restore` | 撤销清空 `{device_id, seqs}` |
| POST | `/api/wrong/master` | 标记已掌握 |
| POST | `/api/wrong/unmaster` | 取消掌握 |
| GET | `/api/records?device_id&page&size&mode&result` | 答题记录 |
| POST | `/api/records/delete` | 批量删除记录 `{device_id, ids}` |
| POST | `/api/records/clear` | 清空记录 `{device_id, scope: all\|exam\|practice}` |
| GET | `/api/stats?device_id` | 学习统计 |

## CI/CD 与部署

### 触发方式

| 触发方式 | 说明 |
|---|---|
| push tag `v*` | **唯一的发布方式**：构建、生成 GitHub Release 并部署，版本号即 tag 名，Release 与 tag 严格对齐 |
| `workflow_dispatch` | 手动触发，可填 `rollback_tag` 回滚到指定版本；不新建 Release |

> 流水线**不监听** `main` 分支 push：普通代码提交不会触发发布，避免生成与 tag 不对齐的「幽灵版本」。发新版本请打 tag（如 `git tag v1.0.20 && git push origin v1.0.20`）。

### 流水线步骤

后端 pytest 自动化测试（发版门禁，失败则阻断后续构建与部署）→ 构建 api/web 双镜像 → 推送 GHCR（版本存档）→ 生成 GitHub Release → 通过 SSH 在目标服务器本地 `docker compose build` 并 `up -d` → 健康检查 → 失败自动回滚。

> 采用服务器本地构建而非拉取 GHCR：国内服务器拉取大镜像层极慢，源码包与依赖源可达，因此 GHCR 仅作版本存档。

### 部署所需 Secrets（仓库 Settings → Secrets → Actions）

| Secret | 说明 |
|---|---|
| `DEPLOY_HOST` | 目标服务器地址 |
| `DEPLOY_PORT` | SSH 端口 |
| `DEPLOY_USER` | SSH 用户 |
| `DEPLOY_KEY` | 专用 SSH 私钥（ed25519） |
| `GITHUB_TOKEN` | 内置，无需手动配置（推 GHCR / 建 Release） |

### 回滚

- **自动**：健康检查失败时自动切回上一版本镜像。
- **手动**：Actions → Run workflow → 填 `rollback_tag` 指定版本。
- 数据卷独立于容器，回滚不丢答题记录。

## 贡献与许可

- **贡献**：欢迎通过 Issue 反馈题目错误、术语问题或功能建议；代码改动请提交 Pull Request，并说明改动动机与影响范围。题库文本、术语与解析风格的修改，建议同步更新 `backend/tools/` 下对应脚本与根目录 `CHANGELOG.md`，保证可复现。后端改动需通过 `pytest` 自动化测试后再提交。
- **许可**：当前仓库**尚未提供 LICENSE 文件**，未明确开源许可证。在未补充许可声明前，请以仓库所有者的说明为准；如需开源，可在仓库根目录添加 LICENSE（如 MIT、Apache-2.0）后再据此使用与分发。
- **免责声明**：题库内容用于个人学习与备考参考，AWS 及相关标识为 Amazon Web Services 的商标，本项目与 AWS 官方无关联。

---

<p align="center">AWS CLF-C02 · 719 题 · 术语修正版 · 模拟考试 / 顺序与随机练习 / 背题模式 / 错题本 · 本地匿名记录</p>
