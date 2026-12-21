#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AWS CLF-C02 Quiz 网站压测脚本（零第三方依赖，Python 3.9+ 均可运行）

特点：
- 真实用户行为建模：支持 mixed（混合）、static（静态资源）、read（只读 API）、
  check（即时判分）、write（单题落库）、exam（完整组卷+交卷）六种场景；
- 每个虚拟用户独立认领匿名设备凭证（/api/device/claim），后续请求自动携带 Cookie；
- 阶梯加压：按 --stages 给定并发梯度逐档运行，每档持续 --duration 秒；
- 安全护栏：滚动错误率、p95 阈值、健康探测连续失败均可触发中止，避免打挂服务；
- 指标完整：总吞吐 RPS、延迟分位（p50/p90/p95/p99/max）、每接口明细、错误分类；
- 自动清理：结束后按设备凭证清空压测产生的答题记录/考试历史（--keep-data 可关闭）。

用法示例：
    python3 tools/loadtest/loadtest.py --url http://127.0.0.1:80 --scenario mixed \
        --stages 5,10,20,40 --duration 10 --json out.json --report out.md

注意：对线上环境压测前请先备份数据库；脚本默认带护栏，仍建议从低并发逐档递增。
"""
import argparse
import http.client
import json
import math
import os
import platform
import random
import re
import socket
import ssl
import sys
import threading
import time
from collections import Counter, defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from urllib.parse import urlparse


# --------------------------------------------------------------------------- #
# HTTP 客户端（Keep-Alive，连接复用）
# --------------------------------------------------------------------------- #
class RequestError(Exception):
    def __init__(self, kind, ms, msg=""):
        super().__init__(msg or kind)
        self.kind = kind
        self.ms = ms


class HttpClient:
    def __init__(self, base, timeout=5.0):
        u = urlparse(base)
        self.scheme = (u.scheme or "http").lower()
        self.host = u.hostname
        self.port = u.port or (443 if self.scheme == "https" else 80)
        self.prefix = (u.path or "").rstrip("/")
        self.timeout = timeout
        self.conn = None
        self.cookie = ""
        self._used = False

    def close(self):
        try:
            if self.conn is not None:
                self.conn.close()
        except Exception:
            pass
        self.conn = None
        self._used = False

    def _ensure(self):
        if self.conn is None:
            if self.scheme == "https":
                ctx = ssl._create_unverified_context()
                self.conn = http.client.HTTPSConnection(self.host, self.port, timeout=self.timeout, context=ctx)
            else:
                self.conn = http.client.HTTPConnection(self.host, self.port, timeout=self.timeout)
            self._used = False

    def request(self, method, path, body=None, retry=True):
        """返回 (status, ms, nbytes, raw_body, headers_dict)；连接类异常抛 RequestError。"""
        data = None
        headers = {
            "Accept": "*/*",
            "Connection": "keep-alive",
            "User-Agent": "aws-quiz-loadtest/1.0",
        }
        if body is not None:
            data = json.dumps(body, separators=(",", ":")).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if self.cookie:
            headers["Cookie"] = "dq_device=" + self.cookie
        full = self.prefix + path
        t0 = time.perf_counter()
        reused = self.conn is not None and self._used
        try:
            self._ensure()
            self.conn.request(method, full, body=data, headers=headers)
            resp = self.conn.getresponse()
            raw = resp.read()
            ms = (time.perf_counter() - t0) * 1000.0
            self._used = True
            hdrs = {}
            for k, v in resp.getheaders():
                k = k.lower()
                if k == "set-cookie" and k in hdrs:
                    hdrs[k] = hdrs[k] + "\n" + v
                else:
                    hdrs[k] = v
            if hdrs.get("connection", "").lower() == "close":
                self.close()
            return resp.status, ms, len(raw), raw, hdrs
        except socket.timeout:
            self.close()
            ms = (time.perf_counter() - t0) * 1000.0
            # 仅对幂等 GET/HEAD 自动重试一次，避免 POST 重放造成重复写入或 400
            if reused and retry and method in ("GET", "HEAD"):
                return self.request(method, path, body, retry=False)
            raise RequestError("timeout", ms, "request timeout")
        except (http.client.HTTPException, OSError) as e:
            self.close()
            ms = (time.perf_counter() - t0) * 1000.0
            if reused and retry and method in ("GET", "HEAD"):
                return self.request(method, path, body, retry=False)
            kind = "timeout" if "timed out" in str(e).lower() else "conn"
            raise RequestError(kind, ms, str(e))


# --------------------------------------------------------------------------- #
# 阶段统计
# --------------------------------------------------------------------------- #
def percentile(sorted_vals, p):
    if not sorted_vals:
        return 0.0
    k = int(math.ceil(p / 100.0 * len(sorted_vals))) - 1
    k = max(0, min(len(sorted_vals) - 1, k))
    return float(sorted_vals[k])


def _r(x, nd=1):
    return round(float(x), nd)


class StageStats:
    def __init__(self, idx, concurrency, duration):
        self.idx = idx
        self.concurrency = concurrency
        self.duration = duration
        self.lock = threading.Lock()
        self.lat = defaultdict(list)       # endpoint -> [ms...]
        self.ep_count = Counter()
        self.ep_err = Counter()
        self.ep_status = defaultdict(Counter)
        self.ep_bytes = Counter()
        self.err_kinds = Counter()
        self.total = 0
        self.errors = 0
        self.nbytes = 0
        self.recent = deque()              # (perf_ts, ok, ms)
        self.stop_event = threading.Event()
        self.t0 = None
        self.t1 = None
        self.started_wall = None
        self.ended_wall = None
        self.aborted = False
        self.abort_reason = ""

    def record(self, ep, status, ms, ok, kind=None, nbytes=0):
        t = time.perf_counter()
        with self.lock:
            self.lat[ep].append(ms)
            self.ep_count[ep] += 1
            self.ep_status[ep][status] += 1
            self.ep_bytes[ep] += nbytes
            self.total += 1
            self.nbytes += nbytes
            if not ok:
                self.errors += 1
                self.ep_err[ep] += 1
                tag = kind if kind else ("http_%s" % status)
                self.err_kinds[tag] += 1
            self.recent.append((t, 1 if ok else 0, ms))
            cutoff = t - 4.0
            while self.recent and self.recent[0][0] < cutoff:
                self.recent.popleft()

    def window(self, now=None, span=2.0):
        """最近 span 秒滚动窗口指标，用于进度打印与护栏判断。"""
        now = now or time.perf_counter()
        with self.lock:
            while self.recent and self.recent[0][0] < now - span:
                self.recent.popleft()
            rows = list(self.recent)
        n = len(rows)
        if not n:
            return {"count": 0, "rps": 0.0, "err_rate": 0.0, "p95": 0.0}
        errs = sum(1 for r in rows if not r[1])
        lats = sorted(r[2] for r in rows)
        elapsed = max(0.2, min(span, now - (self.t0 or now) + 0.2))
        return {
            "count": n,
            "rps": n / elapsed,
            "err_rate": errs / float(n),
            "p95": percentile(lats, 95),
        }

    def summarize(self, stage_abort_reason=""):
        elapsed = max(0.001, (self.t1 or time.perf_counter()) - (self.t0 or time.perf_counter()))
        all_lats = []
        eps = []
        for ep in sorted(self.lat, key=lambda e: -self.ep_count[e]):
            vals = sorted(self.lat[ep])
            all_lats.extend(vals)
            cnt = self.ep_count[ep]
            eps.append({
                "endpoint": ep,
                "count": cnt,
                "rps": _r(cnt / elapsed, 2),
                "errors": self.ep_err[ep],
                "error_rate": _r(self.ep_err[ep] / cnt * 100.0, 2) if cnt else 0.0,
                "p50_ms": _r(percentile(vals, 50)),
                "p95_ms": _r(percentile(vals, 95)),
                "p99_ms": _r(percentile(vals, 99)),
                "max_ms": _r(vals[-1]),
                "status": {str(k): v for k, v in sorted(self.ep_status[ep].items())},
            })
        all_lats.sort()
        return {
            "stage": self.idx,
            "concurrency": self.concurrency,
            "duration_sec": _r(self.duration, 1),
            "elapsed_sec": _r(elapsed, 2),
            "requests": self.total,
            "rps": _r(self.total / elapsed, 2),
            "errors": self.errors,
            "error_rate": _r(self.errors / self.total * 100.0, 2) if self.total else 0.0,
            "bytes": self.nbytes,
            "throughput_mb_s": _r(self.nbytes / elapsed / 1048576.0, 2),
            "p50_ms": _r(percentile(all_lats, 50)),
            "p90_ms": _r(percentile(all_lats, 90)),
            "p95_ms": _r(percentile(all_lats, 95)),
            "p99_ms": _r(percentile(all_lats, 99)),
            "max_ms": _r(all_lats[-1]) if all_lats else 0.0,
            "error_kinds": dict(self.err_kinds),
            "aborted": self.aborted,
            "abort_reason": stage_abort_reason or self.abort_reason,
            "started_at": self.started_wall,
            "ended_at": self.ended_wall,
            "endpoints": eps,
        }


# --------------------------------------------------------------------------- #
# 虚拟用户与设备凭证
# --------------------------------------------------------------------------- #
class VU:
    __slots__ = ("idx", "client", "device_id", "rng", "claimed")

    def __init__(self, idx, base, timeout, seed):
        self.idx = idx
        self.client = HttpClient(base, timeout)
        self.device_id = ""
        self.rng = random.Random(seed * 100003 + idx)
        self.claimed = False


def claim_device(vu):
    try:
        st, ms, n, raw, hdrs = vu.client.request("POST", "/api/device/claim", {"device_id": ""})
        if st != 200:
            return False
        d = json.loads(raw.decode("utf-8"))
        m = re.search(r"dq_device=([^;]+)", hdrs.get("set-cookie", ""))
        if not m or not d.get("device_id"):
            return False
        vu.device_id = d["device_id"]
        vu.client.cookie = m.group(1)
        vu.claimed = True
        return True
    except Exception:
        return False


# --------------------------------------------------------------------------- #
# 场景建模
# --------------------------------------------------------------------------- #
MIXED_WEIGHTS = [
    ("static", 12),
    ("meta", 8),
    ("list", 15),
    ("detail", 10),
    ("check", 15),
    ("submit", 17),
    ("wrong", 8),
    ("stats", 6),
    ("exams", 3),
    ("exam", 6),
]


class Scenario:
    def __init__(self, name, base, timeout, think_ms=0.0, seed=42):
        self.name = name
        self.base = base
        self.timeout = timeout
        self.think_ms = think_ms
        self.seed = seed
        self.total = 720
        self.assets = []
        self.need_device = name != "static"
        boot = HttpClient(base, timeout)
        try:
            st, ms, n, raw, h = boot.request("GET", "/api/meta")
            if st == 200:
                self.total = max(1, int(json.loads(raw.decode("utf-8")).get("total") or 720))
        except Exception:
            pass
        if name in ("static", "mixed"):
            try:
                st, ms, n, raw, h = boot.request("GET", "/")
                if st == 200:
                    html = raw.decode("utf-8", "ignore")
                    self.assets = sorted(set(re.findall(r"/assets/[A-Za-z0-9._\-]+", html)))
            except Exception:
                pass
            finally:
                boot.close()

    # ---- 基础动作 -------------------------------------------------------- #
    def _seq(self, rng):
        return rng.randint(1, self.total)

    def _ans(self, rng):
        return rng.choice(("A", "B", "C", "D"))

    def pick_static(self, rng):
        if not self.assets:
            return "/"
        r = rng.random()
        if r < 0.08:
            return "/"
        if r < 0.12:
            return "/sw.js"
        if r < 0.15:
            return "/manifest.json"
        return rng.choice(self.assets)

    def _get(self, stats, vu, path, label=None):
        return call(stats, vu, "GET", path, None, label)

    def _post(self, stats, vu, path, body, label=None):
        return call(stats, vu, "POST", path, body, label)

    # ---- 单步动作 -------------------------------------------------------- #
    def act_static(self, stats, vu):
        path = self.pick_static(vu.rng)
        if path == "/":
            label = "GET /"
        elif path.startswith("/assets/"):
            label = "GET /assets/*"
        else:
            label = "GET " + path
        self._get(stats, vu, path, label)

    def act_meta(self, stats, vu):
        if vu.rng.random() < 0.65:
            self._get(stats, vu, "/api/meta", "GET /api/meta")
        else:
            self._get(stats, vu, "/api/domains", "GET /api/domains")

    def act_list(self, stats, vu):
        page = vu.rng.randint(1, 12)
        self._get(stats, vu, "/api/questions?page=%d&size=20&device_id=%s" % (page, vu.device_id),
                  "GET /api/questions")

    def act_detail(self, stats, vu):
        seq = self._seq(vu.rng)
        self._get(stats, vu, "/api/questions/%d?device_id=%s" % (seq, vu.device_id),
                  "GET /api/questions/{seq}")

    def act_check(self, stats, vu):
        self._post(stats, vu, "/api/check",
                   {"seq": self._seq(vu.rng), "answer": self._ans(vu.rng),
                    "device_id": vu.device_id, "mode": "practice"},
                   "POST /api/check")

    def act_submit(self, stats, vu):
        self._post(stats, vu, "/api/submit",
                   {"seq": self._seq(vu.rng), "answer": self._ans(vu.rng),
                    "device_id": vu.device_id, "mode": "practice"},
                   "POST /api/submit")

    def act_wrong(self, stats, vu):
        self._get(stats, vu, "/api/wrong?device_id=%s&page=1&size=50" % vu.device_id,
                  "GET /api/wrong")

    def act_stats(self, stats, vu):
        self._get(stats, vu, "/api/stats?device_id=%s" % vu.device_id, "GET /api/stats")

    def act_exams(self, stats, vu):
        self._get(stats, vu, "/api/exams?device_id=%s&page=1&size=20" % vu.device_id,
                  "GET /api/exams")

    def act_exam_flow(self, stats, vu):
        ok, st, ms, raw, h = self._post(
            stats, vu, "/api/exam/create",
            {"device_id": vu.device_id, "mode": "exam", "count": 10, "order": "random"},
            "POST /api/exam/create")
        if not ok:
            return
        try:
            d = json.loads(raw.decode("utf-8"))
            eid = d["exam_id"]
            answers = [{"seq": q["seq"], "answer": self._ans(vu.rng)} for q in d.get("questions", [])]
        except Exception:
            return
        self._post(stats, vu, "/api/exam/submit",
                   {"exam_id": eid, "device_id": vu.device_id, "answers": answers},
                   "POST /api/exam/submit")

    # ---- 单次迭代 -------------------------------------------------------- #
    def run_iteration(self, vu, stats):
        name = self.name
        rng = vu.rng
        if name == "static":
            self.act_static(stats, vu)
        elif name == "read":
            r = rng.random()
            if r < 0.10:
                self.act_meta(stats, vu)
            elif r < 0.15:
                self._get(stats, vu, "/api/domains", "GET /api/domains")
            elif r < 0.55:
                self.act_list(stats, vu)
            elif r < 0.75:
                self.act_detail(stats, vu)
            elif r < 0.85:
                self.act_wrong(stats, vu)
            elif r < 0.93:
                self.act_stats(stats, vu)
            else:
                self.act_exams(stats, vu)
        elif name == "check":
            self.act_check(stats, vu)
        elif name == "write":
            self.act_submit(stats, vu)
        elif name == "exam":
            self.act_exam_flow(stats, vu)
            self.act_exams(stats, vu)
        elif name == "mixed":
            r = rng.random() * 100.0
            acc = 0.0
            pick = MIXED_WEIGHTS[-1][0]
            for act, w in MIXED_WEIGHTS:
                acc += w
                if r < acc:
                    pick = act
                    break
            if pick == "static":
                self.act_static(stats, vu)
            elif pick == "meta":
                self.act_meta(stats, vu)
            elif pick == "list":
                self.act_list(stats, vu)
            elif pick == "detail":
                self.act_detail(stats, vu)
            elif pick == "check":
                self.act_check(stats, vu)
            elif pick == "submit":
                self.act_submit(stats, vu)
            elif pick == "wrong":
                self.act_wrong(stats, vu)
            elif pick == "stats":
                self.act_stats(stats, vu)
            elif pick == "exams":
                self.act_exams(stats, vu)
            elif pick == "exam":
                self.act_exam_flow(stats, vu)
        else:
            raise ValueError("unknown scenario: " + name)


def call(stats, vu, method, path, body=None, label=None):
    ep = label or (method + " " + path.split("?")[0])
    try:
        st, ms, n, raw, hdrs = vu.client.request(method, path, body)
        ok = 200 <= st < 300
        stats.record(ep, st, ms, ok, None if ok else ("http_%d" % st), n)
        return ok, st, ms, raw, hdrs
    except RequestError as e:
        stats.record(ep, 0, e.ms, False, e.kind, 0)
        return False, 0, e.ms, b"", {}


# --------------------------------------------------------------------------- #
# 健康探测线程
# --------------------------------------------------------------------------- #
class HealthProbe(threading.Thread):
    def __init__(self, base, timeout, interval=1.5):
        super().__init__(daemon=True)
        self.base = base
        self.timeout = timeout
        self.interval = interval
        self._stop = threading.Event()
        self.lock = threading.Lock()
        self.samples = 0
        self.ok = 0
        self.fails = 0
        self.consecutive_fails = 0
        self.max_consecutive_fails = 0
        self.lat = []
        self.abort_tripped = False

    def run(self):
        client = HttpClient(self.base, min(self.timeout, 3.0))
        i = 0
        while not self._stop.is_set():
            path = "/health" if i % 2 == 0 else "/api/meta"
            i += 1
            ok = False
            ms = 0.0
            try:
                st, ms, n, raw, h = client.request("GET", path)
                ok = st == 200
            except RequestError as e:
                ms = e.ms
            with self.lock:
                self.samples += 1
                self.lat.append(ms)
                if ok:
                    self.ok += 1
                    self.consecutive_fails = 0
                else:
                    self.fails += 1
                    self.consecutive_fails += 1
                    self.max_consecutive_fails = max(self.max_consecutive_fails, self.consecutive_fails)
                    if self.consecutive_fails >= 3:
                        self.abort_tripped = True
            self._stop.wait(self.interval)
        client.close()

    def stop(self):
        self._stop.set()

    def summary(self):
        with self.lock:
            lats = sorted(self.lat)
            return {
                "samples": self.samples,
                "ok": self.ok,
                "fails": self.fails,
                "max_consecutive_fails": self.max_consecutive_fails,
                "p50_ms": _r(percentile(lats, 50)),
                "p95_ms": _r(percentile(lats, 95)),
                "max_ms": _r(lats[-1]) if lats else 0.0,
                "abort_tripped": self.abort_tripped,
            }


# --------------------------------------------------------------------------- #
# 执行器
# --------------------------------------------------------------------------- #
def iso_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def fmt_stage_line(s):
    return ("  #{idx} C={c:<4} {req:>7} req  {rps:>8.1f} req/s  err={err:>5.2f}%  "
            "p50={p50:>6.1f}  p95={p95:>7.1f}  p99={p99:>7.1f}  max={mx:>7.1f} ms").format(
        idx=s["stage"], c=s["concurrency"], req=s["requests"], rps=s["rps"],
        err=s["error_rate"], p50=s["p50_ms"], p95=s["p95_ms"], p99=s["p99_ms"], mx=s["max_ms"])


def build_markdown(result):
    m = result["meta"]
    lines = []
    lines.append("# 压测结果：%s" % m.get("label", m["scenario"]))
    lines.append("")
    lines.append("- 目标：`%s`" % m["url"])
    lines.append("- 场景：`%s`；每档时长 %ss；超时 %ss" % (m["scenario"], m["duration"], m["timeout"]))
    lines.append("- 时间：%s ~ %s" % (m["started_at"], m["finished_at"]))
    lines.append("- 护栏：错误率 ≤ %.1f%%，p95 ≤ %sms；滚动错误率 ≥ %.0f%% 或健康探测连续失败 3 次即中止"
                 % (m["max_error_rate"] * 100, m["max_p95_ms"], m["abort_error_rate"] * 100))
    lines.append("")
    lines.append("## 各档汇总")
    lines.append("")
    lines.append("| 并发 | 请求数 | RPS | 错误率 | p50(ms) | p95(ms) | p99(ms) | max(ms) | 结论 |")
    lines.append("|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for s in result["stages"]:
        note = "中止：" + s["abort_reason"] if s["aborted"] else ("通过" if s["passed"] else "未达标")
        lines.append("| %d | %d | %.1f | %.2f%% | %.1f | %.1f | %.1f | %.1f | %s |" % (
            s["concurrency"], s["requests"], s["rps"], s["error_rate"],
            s["p50_ms"], s["p95_ms"], s["p99_ms"], s["max_ms"], note))
    lines.append("")
    lines.append("## 各接口明细（按档位）")
    for s in result["stages"]:
        lines.append("")
        lines.append("### 并发 %d（RPS %.1f）" % (s["concurrency"], s["rps"]))
        lines.append("")
        lines.append("| 接口 | 请求数 | RPS | 错误率 | p50 | p95 | p99 | max | 状态码 |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---|")
        for e in s["endpoints"]:
            st = ", ".join("%s×%d" % (k, v) for k, v in e["status"].items())
            lines.append("| `%s` | %d | %.1f | %.2f%% | %.1f | %.1f | %.1f | %.1f | %s |" % (
                e["endpoint"], e["count"], e["rps"], e["error_rate"],
                e["p50_ms"], e["p95_ms"], e["p99_ms"], e["max_ms"], st))
        if s["error_kinds"]:
            lines.append("")
            lines.append("错误分类：%s" % ", ".join("%s×%d" % (k, v) for k, v in s["error_kinds"].items()))
    cl = result.get("cleanup")
    if cl is not None:
        lines.append("")
        lines.append("## 数据清理")
        lines.append("")
        lines.append("- 虚拟用户设备数：%d；清理成功：%d；清理失败：%d" % (
            cl["devices"], cl["ok"], cl["failed"]))
    hp = result.get("health")
    if hp:
        lines.append("")
        lines.append("## 健康探测")
        lines.append("")
        lines.append("- 采样 %d 次，失败 %d 次，最大连续失败 %d 次；延迟 p50 %.1fms / p95 %.1fms / max %.1fms" % (
            hp["samples"], hp["fails"], hp["max_consecutive_fails"], hp["p50_ms"], hp["p95_ms"], hp["max_ms"]))
    ce = result.get("ceiling")
    if ce:
        lines.append("")
        lines.append("## 负载上限判定")
        lines.append("")
        if ce.get("sustainable_concurrency"):
            lines.append("- 通过护栏的最高档位：并发 %d，吞吐 %.1f req/s，p95 %.1f ms" % (
                ce["sustainable_concurrency"], ce["rps"], ce["p95_ms"]))
        else:
            lines.append("- 没有任何档位通过护栏")
        if ce.get("note"):
            lines.append("- 说明：%s" % ce["note"])
    lines.append("")
    return "\n".join(lines)


def run(args):
    stages = [int(x) for x in args.stages.split(",") if x.strip()]
    if not stages or any(s <= 0 for s in stages):
        raise SystemExit("--stages 需为逗号分隔的正整数，如 5,10,20,40")
    if any(stages[i] > stages[i + 1] for i in range(len(stages) - 1)):
        raise SystemExit("--stages 必须为非递减序列（阶梯加压）")
    if args.abort_p95_ms and args.abort_p95_ms < args.max_p95_ms:
        raise SystemExit("--abort-p95-ms 应大于等于 --max-p95-ms")

    started_at = iso_now()
    scenario = Scenario(args.scenario, args.url, args.timeout, args.think_ms, args.seed)
    print("压测开始：url=%s scenario=%s stages=%s duration=%ss timeout=%ss 题库=%d 静态资源=%d 个" % (
        args.url, args.scenario, stages, args.duration, args.timeout, scenario.total, len(scenario.assets)))
    sys.stdout.flush()

    health = HealthProbe(args.url, args.timeout)
    health.start()

    pool = []
    results = []
    abort_all = False
    pool_lock = threading.Lock()

    def ensure_pool(need):
        missing = need - len(pool)
        if missing <= 0:
            return
        new_vus = [VU(len(pool) + i, args.url, args.timeout, args.seed) for i in range(missing)]
        if scenario.need_device:
            t0 = time.time()
            with ThreadPoolExecutor(max_workers=min(16, max(1, missing))) as ex:
                oks = list(ex.map(claim_device, new_vus))
            claimed = sum(1 for x in oks if x)
            print("  [准备] 新认领设备凭证 %d/%d（%.1fs）" % (claimed, missing, time.time() - t0))
            if claimed == 0:
                raise SystemExit("无法认领设备凭证，终止压测（请检查目标地址与 /api/device/claim）")
        pool.extend(new_vus)
        # 预热连接（不记录指标）
        warm = new_vus[:]
        def _warm(v):
            try:
                v.client.request("GET", "/api/meta")
            except Exception:
                pass
        with ThreadPoolExecutor(max_workers=min(16, max(1, len(warm)))) as ex:
            list(ex.map(_warm, warm))

    def worker(vu, stats):
        try:
            while not stats.stop_event.is_set():
                if health.abort_tripped:
                    break
                scenario.run_iteration(vu, stats)
                if scenario.think_ms > 0:
                    time.sleep(vu.rng.uniform(0, scenario.think_ms) / 1000.0)
        except Exception as e:  # 防御：单 worker 异常不拖垮整体
            sys.stderr.write("  [warn] worker#%d error: %r\n" % (vu.idx, e))

    for idx, c in enumerate(stages, 1):
        if abort_all:
            break
        ensure_pool(c)
        stats = StageStats(idx, c, args.duration)
        stats.t0 = time.perf_counter()
        stats.started_wall = int(time.time() * 1000)
        threads = []
        for vu in pool[:c]:
            t = threading.Thread(target=worker, args=(vu, stats), daemon=True)
            t.start()
            threads.append(t)
        print("  [档位 %d/%d] 并发 %d 开始，持续 %ss" % (idx, len(stages), c, args.duration))
        sys.stdout.flush()

        last_print = stats.t0
        abort_reason = ""
        while True:
            now = time.perf_counter()
            if now - stats.t0 >= args.duration:
                break
            time.sleep(0.5)
            now = time.perf_counter()
            if now - last_print >= 1.0:
                w = stats.window(now)
                print("    t=%4.1fs  rps≈%7.1f  err≈%5.1f%%  p95≈%7.1fms  (窗口 %d)" % (
                    now - stats.t0, w["rps"], w["err_rate"] * 100, w["p95"], w["count"]))
                sys.stdout.flush()
                last_print = now
            w = stats.window(now)
            if health.abort_tripped:
                abort_reason = "健康探测连续失败，主动中止"
                break
            if w["count"] >= 30 and w["err_rate"] >= args.abort_error_rate:
                abort_reason = "滚动错误率 %.1f%% ≥ %.0f%%" % (w["err_rate"] * 100, args.abort_error_rate * 100)
                break
            if args.abort_p95_ms and w["count"] >= 30 and w["p95"] >= args.abort_p95_ms:
                abort_reason = "滚动 p95 %.0fms ≥ %sms" % (w["p95"], args.abort_p95_ms)
                break

        stats.stop_event.set()
        deadline = time.time() + args.timeout + 2.0
        for t in threads:
            t.join(timeout=max(0.05, deadline - time.time()))
        stats.t1 = time.perf_counter()
        stats.ended_wall = int(time.time() * 1000)
        if abort_reason:
            stats.aborted = True
            stats.abort_reason = abort_reason

        summary = stats.summarize(abort_reason)
        # 护栏判定
        passed = True
        fail_reasons = []
        if abort_reason:
            passed = False
            fail_reasons.append(abort_reason)
        if summary["error_rate"] > args.max_error_rate * 100.0:
            passed = False
            fail_reasons.append("错误率 %.2f%% > %.1f%%" % (summary["error_rate"], args.max_error_rate * 100))
        if summary["p95_ms"] > args.max_p95_ms:
            passed = False
            fail_reasons.append("p95 %.1fms > %.1fms" % (summary["p95_ms"], args.max_p95_ms))
        summary["passed"] = passed
        if fail_reasons and not summary["abort_reason"]:
            summary["abort_reason"] = "；".join(fail_reasons)
            summary["aborted"] = True
        print(fmt_stage_line(summary) + ("  [未通过]" if not passed else "  [通过]"))
        if not passed:
            print("  [护栏] 本档未通过：%s → 停止继续加压" % "；".join(fail_reasons))
        results.append(summary)

        if not passed:
            abort_all = True
            # 若为运行中主动中止（如错误率飙升），后面的档位不再执行

    # 清理压测数据
    cleanup = None
    if scenario.need_device and pool:
        def _clear(vu):
            if not vu.claimed:
                return False
            try:
                st, ms, n, raw, h = vu.client.request(
                    "POST", "/api/records/clear",
                    {"device_id": vu.device_id, "scope": "all"})
                return st == 200
            except Exception:
                return False
        if args.keep_data:
            cleanup = {"devices": len(pool), "ok": 0, "failed": 0, "skipped": True}
        else:
            with ThreadPoolExecutor(max_workers=8) as ex:
                oks = list(ex.map(_clear, pool))
            cleanup = {"devices": len(pool), "ok": sum(1 for x in oks if x),
                       "failed": sum(1 for x in oks if not x), "skipped": False}
            print("  [清理] 设备 %d 个：成功 %d，失败 %d" % (
                cleanup["devices"], cleanup["ok"], cleanup["failed"]))

    health.stop()
    try:
        health.join(timeout=4.0)
    except Exception:
        pass
    health_summary = health.summary()

    # 负载上限判定
    passed_stages = [s for s in results if s["passed"]]
    ceiling = {"sustainable_concurrency": None, "rps": None, "p95_ms": None, "note": ""}
    if passed_stages:
        best = passed_stages[-1]
        ceiling = {
            "sustainable_concurrency": best["concurrency"],
            "rps": best["rps"],
            "p95_ms": best["p95_ms"],
            "note": "",
        }
        failed = [s for s in results if not s["passed"]]
        last = results[-1]
        if failed:
            ceiling["note"] = "并发 %d 时未通过护栏（%s），上限位于 %d~%d 并发之间。" % (
                failed[0]["concurrency"], failed[0]["abort_reason"], best["concurrency"], failed[0]["concurrency"])
        elif last is best:
            ceiling["note"] = "最高档位并发 %d 仍通过护栏，未探测到拐点，可继续提高 --stages 上限。" % best["concurrency"]
    else:
        ceiling["note"] = "首档即未通过护栏：%s" % results[0]["abort_reason"] if results else ""
    # 饱和提示：并发升高但 RPS 增幅 <15%，且 p95 上升 >50%
    for a, b in zip(results, results[1:]):
        if b["passed"] and b["concurrency"] >= a["concurrency"] * 1.5:
            rps_gain = (b["rps"] - a["rps"]) / max(0.01, a["rps"])
            p95_ratio = b["p95_ms"] / max(0.01, a["p95_ms"])
            if rps_gain < 0.15 and p95_ratio > 1.5:
                ceiling["note"] = (ceiling["note"] + " 饱和信号：并发 %d→%d，RPS 仅 +%.0f%% 而 p95 ×%.1f。" % (
                    a["concurrency"], b["concurrency"], rps_gain * 100, p95_ratio)).strip()
                break

    result = {
        "meta": {
            "label": args.label or args.scenario,
            "url": args.url,
            "scenario": args.scenario,
            "stages": stages,
            "duration": args.duration,
            "timeout": args.timeout,
            "think_ms": args.think_ms,
            "max_error_rate": args.max_error_rate,
            "max_p95_ms": args.max_p95_ms,
            "abort_error_rate": args.abort_error_rate,
            "abort_p95_ms": args.abort_p95_ms,
            "keep_data": args.keep_data,
            "started_at": started_at,
            "finished_at": iso_now(),
            "client": {"python": platform.python_version(), "os": platform.platform()},
            "questions": scenario.total,
            "static_assets": scenario.assets,
        },
        "stages": results,
        "health": health_summary,
        "cleanup": cleanup,
        "ceiling": ceiling,
    }

    print("")
    print("=" * 78)
    print("压测完成：场景 %s" % args.scenario)
    for s in results:
        print(fmt_stage_line(s) + ("" if s["passed"] else "  ✗"))
    print("健康探测：采样 %d 次，失败 %d 次，最大连续失败 %d 次" % (
        health_summary["samples"], health_summary["fails"], health_summary["max_consecutive_fails"]))
    if ceiling["sustainable_concurrency"]:
        print("最高通过档位：并发 %d，吞吐 %.1f req/s，p95 %.1f ms" % (
            ceiling["sustainable_concurrency"], ceiling["rps"], ceiling["p95_ms"]))
    if ceiling["note"]:
        print("判定说明：%s" % ceiling["note"])

    if args.json:
        outp = os.path.abspath(args.json)
        os.makedirs(os.path.dirname(outp) or ".", exist_ok=True)
        with open(outp, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print("JSON 结果已写入：%s" % outp)
    if args.report:
        outp = os.path.abspath(args.report)
        os.makedirs(os.path.dirname(outp) or ".", exist_ok=True)
        with open(outp, "w", encoding="utf-8") as f:
            f.write(build_markdown(result))
        print("Markdown 报告已写入：%s" % outp)
    return 0 if any(s["passed"] for s in results) else 2


def main():
    ap = argparse.ArgumentParser(description="AWS CLF-C02 Quiz 压测脚本（零依赖）")
    ap.add_argument("--url", default=os.environ.get("LOADTEST_URL", "http://127.0.0.1:80"),
                    help="目标地址（默认 %(default)s，可用环境变量 LOADTEST_URL）")
    ap.add_argument("--scenario", default="mixed",
                    choices=["mixed", "static", "read", "check", "write", "exam"],
                    help="压测场景（默认 mixed）")
    ap.add_argument("--stages", default="5,10,20,40",
                    help="并发阶梯，逗号分隔且非递减，如 5,10,20,40（默认 %(default)s）")
    ap.add_argument("--duration", type=float, default=10.0, help="每档持续秒数（默认 10）")
    ap.add_argument("--timeout", type=float, default=5.0, help="单请求超时秒数（默认 5）")
    ap.add_argument("--think-ms", type=float, default=0.0, help="每次迭代随机思考时间上限毫秒（默认 0）")
    ap.add_argument("--seed", type=int, default=42, help="随机种子（默认 42）")
    ap.add_argument("--label", default="", help="结果标签（写入报告标题）")
    ap.add_argument("--max-error-rate", type=float, default=0.05, help="单档可接受最大错误率（默认 0.05）")
    ap.add_argument("--max-p95-ms", type=float, default=2000.0, help="单档可接受最大 p95 毫秒（默认 2000）")
    ap.add_argument("--abort-error-rate", type=float, default=0.50, help="运行中滚动错误率中止阈值（默认 0.50）")
    ap.add_argument("--abort-p95-ms", type=float, default=0.0, help="运行中滚动 p95 中止阈值毫秒（默认 0=不启用）")
    ap.add_argument("--keep-data", action="store_true", help="保留压测产生的数据（默认结束后清理）")
    ap.add_argument("--json", default="", help="输出 JSON 结果路径")
    ap.add_argument("--report", default="", help="输出 Markdown 报告路径")
    args = ap.parse_args()
    try:
        sys.exit(run(args))
    except KeyboardInterrupt:
        print("\n用户中断")
        sys.exit(130)


if __name__ == "__main__":
    main()
