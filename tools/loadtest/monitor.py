#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
压测期间服务器资源采样器（仅 Linux，零依赖）。

采集：主机 CPU 利用率、1 分钟负载、内存、容器 CPU/内存（docker stats）、
压测进程（命令行含 loadtest.py）CPU 占用。输出 CSV，时间戳为毫秒纪元，可与压测 JSON 对齐。

用法（在服务器上）：
    python3 monitor.py --out monitor.csv --duration 60 --interval 2
"""
import argparse
import os
import subprocess
import time


def read_stat():
    with open("/proc/stat") as f:
        parts = f.readline().split()
    vals = [int(x) for x in parts[1:]]
    idle = vals[3] + vals[4]  # idle + iowait
    return idle, sum(vals)


def read_mem_mb():
    d = {}
    with open("/proc/meminfo") as f:
        for line in f:
            k, v = line.split(":", 1)
            d[k] = int(v.split()[0])
    return d.get("MemTotal", 0) / 1024.0, d.get("MemAvailable", 0) / 1024.0


def read_load1():
    with open("/proc/loadavg") as f:
        return float(f.read().split()[0])


def read_gen_cpu_seconds():
    """累计压测进程 CPU 秒数（扫描 /proc 中 cmdline 含 loadtest.py 的进程）。"""
    ticks = os.sysconf("SC_CLK_TCK")
    total = 0
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            with open("/proc/%s/cmdline" % pid, "rb") as f:
                cmd = f.read()
            if b"loadtest.py" not in cmd:
                continue
            with open("/proc/%s/stat" % pid, "r") as f:
                st = f.read()
            rest = st.rsplit(")", 1)[1].split()
            total += int(rest[11]) + int(rest[12])  # utime + stime
        except (OSError, IndexError, ValueError):
            pass
    return total / float(ticks)


def parse_docker_stats():
    """返回 {容器名: (cpu_pct, mem_mb)}"""
    out = {}
    try:
        raw = subprocess.check_output(
            ["docker", "stats", "--no-stream", "--format", "{{.Name}}|{{.CPUPerc}}|{{.MemUsage}}"],
            stderr=subprocess.DEVNULL, timeout=8)
    except Exception:
        return out
    for line in raw.decode("utf-8", "ignore").splitlines():
        parts = line.split("|")
        if len(parts) != 3:
            continue
        name, cpu, mem = parts[0].strip(), parts[1].strip().rstrip("%"), parts[2].strip()
        try:
            cpu_v = float(cpu)
        except ValueError:
            cpu_v = 0.0
        mem_v = 0.0
        try:
            used = mem.split("/")[0].strip()
            num = float("".join(ch for ch in used if ch.isdigit() or ch == "."))
            if "GiB" in used:
                num *= 1024.0
            elif "KiB" in used:
                num /= 1024.0
            mem_v = num
        except Exception:
            pass
        out[name] = (cpu_v, mem_v)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--duration", type=float, default=60.0)
    ap.add_argument("--interval", type=float, default=2.0)
    args = ap.parse_args()

    cols = ["ts_ms", "load1", "cpu_busy_pct", "mem_used_mb", "mem_avail_mb",
            "api_cpu_pct", "api_mem_mb", "web_cpu_pct", "web_mem_mb", "gen_cpu_pct"]
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(",".join(cols) + "\n")
        f.flush()
        prev_idle, prev_total = read_stat()
        prev_gen = read_gen_cpu_seconds()
        prev_ts = time.time()
        end = prev_ts + args.duration
        while True:
            loop_start = time.time()
            idle, total = read_stat()
            dt = max(0.001, loop_start - prev_ts)
            d_total = max(1, total - prev_total)
            busy = 100.0 * (1.0 - (idle - prev_idle) / float(d_total))
            gen = read_gen_cpu_seconds()
            gen_pct = 100.0 * (gen - prev_gen) / dt
            mem_total, mem_avail = read_mem_mb()
            ds = parse_docker_stats()
            api = ds.get("aws-quiz-api", (0.0, 0.0))
            web = ds.get("aws-quiz-web", (0.0, 0.0))
            row = [
                int(loop_start * 1000),
                round(read_load1(), 2),
                round(max(0.0, min(100.0, busy)), 1),
                round(mem_total - mem_avail, 1),
                round(mem_avail, 1),
                round(api[0], 1), round(api[1], 1),
                round(web[0], 1), round(web[1], 1),
                round(max(0.0, gen_pct), 1),
            ]
            f.write(",".join(str(x) for x in row) + "\n")
            f.flush()
            prev_idle, prev_total, prev_gen, prev_ts = idle, total, gen, loop_start
            if time.time() >= end:
                break
            sleep_for = args.interval - (time.time() - loop_start)
            if sleep_for > 0:
                time.sleep(sleep_for)


if __name__ == "__main__":
    main()
