# 压测工具（loadtest）

零第三方依赖的压测脚本（Python 3.9+），用于评估 AWS CLF-C02 刷题网站在真实接口组合下的吞吐上限、延迟拐点与稳定性。实测结果见 [`docs/loadtest-report.md`](../../docs/loadtest-report.md)。

## 文件说明

| 文件 | 作用 |
|---|---|
| `loadtest.py` | 主压测脚本：阶梯加压、场景建模、指标统计、护栏中止、测试数据清理、JSON/Markdown 报告输出 |
| `monitor.py` | 服务器资源采样器（仅 Linux）：采集主机 CPU、内存、load、`docker stats` 容器 CPU/内存、压测进程 CPU，输出 CSV |

## 快速开始

```bash
# 1）压测前先备份数据库（以线上部署目录为例）
ssh root@<host> 'cp -a /opt/aws-quiz/data/quiz.db /opt/aws-quiz/backups/quiz-before-loadtest-$(date +%Y%m%d-%H%M%S).db'

# 2）把脚本放到被测服务器上（避免公网 RTT 干扰；脚本在服务器本机压 127.0.0.1:80）
scp tools/loadtest/loadtest.py tools/loadtest/monitor.py root@<host>:/root/loadtest/

# 3）在服务器上运行：采样器 + 混合场景阶梯加压
ssh root@<host> 'cd /root/loadtest && \
  (python3 monitor.py --out results/mixed_monitor.csv --duration 95 --interval 2 >/dev/null 2>&1 &) ; \
  python3 loadtest.py --url http://127.0.0.1:80 --scenario mixed \
    --stages 5,10,20,40,80,160 --duration 8 \
    --label mixed --json results/mixed.json --report results/mixed.md'
```

本地开发环境也可以直接对 `http://127.0.0.1:8000` 或经 SSH 隧道转发后的地址运行；注意公网/隧道往返延迟会叠加到每个请求上，跨网络测量的吞吐会低于服务端真实能力。

## 场景说明

| 场景 | 行为 | 适用目的 |
|---|---|---|
| `mixed`（默认） | 接近真实用户：浏览静态页/资源 12%、元数据 8%、题库列表 15%、题目详情 10%、即时判分 15%、单题提交 17%、错题本 8%、统计 6%、考试历史 3%、组卷+交卷 6% | 评估整体业务容量 |
| `static` | 仅请求 `/`、`/assets/*`、`/sw.js`、`/manifest.json` | 评估 nginx 静态托管上限 |
| `read` | 仅 GET API：meta/domains/列表/详情/错题本/统计/考试历史 | 评估纯读接口上限 |
| `check` | 仅 `POST /api/check`（不落库） | 评估即时判分（纯 CPU）上限 |
| `write` | 仅 `POST /api/submit`（每次写 1 条记录） | 评估 SQLite 单题落库上限 |
| `exam` | `POST /api/exam/create`（10 题）→ `POST /api/exam/submit` → `GET /api/exams` | 评估组卷 / 交卷写事务上限 |

每个虚拟用户（VU）启动时独立调用 `POST /api/device/claim` 认领匿名设备凭证，后续请求自动携带 `dq_device` Cookie；压测结束后会按设备逐一调用 `POST /api/records/clear`（`scope=all`）清理本脚本产生的答题记录、考试与掌握标记（`--keep-data` 可关闭）。

## 参数

| 参数 | 默认 | 说明 |
|---|---|---|
| `--url` | `http://127.0.0.1:80` | 目标地址（也可用环境变量 `LOADTEST_URL`） |
| `--scenario` | `mixed` | 场景：`mixed` / `static` / `read` / `check` / `write` / `exam` |
| `--stages` | `5,10,20,40` | 并发阶梯（逗号分隔、非递减），如 `5,10,20,40,80,160` |
| `--duration` | `10` | 每档持续秒数 |
| `--timeout` | `5` | 单请求超时秒数 |
| `--think-ms` | `0` | 每次迭代随机思考时间上限（毫秒），0 表示不留思考时间 |
| `--max-error-rate` | `0.05` | 单档可接受最大错误率；超过则该档判定未通过并停止加压 |
| `--max-p95-ms` | `2000` | 单档可接受最大 p95；超过则判定未通过并停止加压 |
| `--abort-error-rate` | `0.50` | 运行中最近 2 秒滚动错误率达到该值立即中止当前档 |
| `--abort-p95-ms` | `0` | 运行中滚动 p95 达到该值立即中止（0 为不启用） |
| `--keep-data` | 关 | 保留压测数据（默认结束后清理） |
| `--json` / `--report` | 空 | 输出 JSON 结果 / Markdown 报告路径 |
| `--label` | 场景名 | 写入报告的标签 |

## 安全护栏与注意事项

- **先备份、再压测**：脚本虽会自动清理压测设备产生的数据，但会真实写入 SQLite 并短暂占用数据库锁，线上压测前务必备份 `quiz.db`。
- **从低并发起步**：建议首轮 `--stages 1,2,5`，确认链路与清理正常后再按实测拐点选档位。
- **三道自动保护**：① 最近 2 秒滚动错误率 ≥ 50% 立即中止；② 健康探测（交替请求 `/health` 与 `/api/meta`，间隔 1.5s）连续失败 3 次立即中止；③ 任一档错误率 > 5% 或 p95 > 2000ms 则不再继续加码。
- **仅对幂等 GET/HEAD 自动重试**：POST 不重放，避免重复写入或出现「该试卷已提交」类 400 假错误。
- **数据清理**：`scope=all` 只影响本次压测认领的设备 ID，不触碰既有用户数据；清理不收缩 SQLite 文件体积，属正常现象。
- **压测机资源**：`monitor.py` 中的 `gen_cpu_pct` 采样压测进程 CPU；若压测进程与被测服务同机（如 2 核服务器），压测进程本身会分走 CPU，测得的容量是**保守下限**。更高精度的上限评估建议把压测机放到独立主机上，仅通过网络访问目标。

## monitor.py 输出字段

`ts_ms, load1, cpu_busy_pct, mem_used_mb, mem_avail_mb, api_cpu_pct, api_mem_mb, web_cpu_pct, web_mem_mb, gen_cpu_pct`

其中 `api_*` 对应 `aws-quiz-api` 容器、`web_*` 对应 `aws-quiz-web` 容器（Docker Compose 服务名）；时间戳为毫秒纪元，可与压测 JSON 中每档的 `started_at` / `ended_at` 对齐分析。
