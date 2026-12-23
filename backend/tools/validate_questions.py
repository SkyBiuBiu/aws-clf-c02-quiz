# -*- coding: utf-8 -*-
"""题库结构校验：python backend/tools/validate_questions.py [--bank clf-c02|soa-c03|all] [--orig 备份.json]

校验项：
1. 题号 seq 连续 1..N，domain 属于该题库注册考域
2. 选项 3–6 个（CLF-C02 为 4–5）、字母从 A 连续、文本非空；answer 非空且字母均存在于选项中
3. 文本健康度（.warn）：无 HTML 残留、括号配对、无汉字间空格、无中英紧贴、无双空格
4. 若给出 --orig：seq/orig/domain/answer 与原始文件完全一致（只允许改文本）
"""
import collections
import json
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from banks.registry import BANKS, get_bank  # noqa: E402

CJK = "\u4e00-\u9fff"
errs = []
warns = []

bank_arg = "all"
if "--bank" in sys.argv:
    bank_arg = sys.argv[sys.argv.index("--bank") + 1]
targets = list(BANKS.keys()) if bank_arg == "all" else [bank_arg]
assert all(b in BANKS for b in targets), f"未知题库: {targets}"

for bid in targets:
    spec = BANKS[bid]
    qs = json.loads(spec["file"].read_text(encoding="utf-8"))
    n = len(qs)
    print(f"=== {bid} ({spec['name']}) 题数 {n} ===")
    if [q["seq"] for q in qs] != list(range(1, n + 1)):
        errs.append(f"[{bid}] seq 不是 1..{n} 连续")
    dom = collections.Counter(q["domain"] for q in qs)
    bad_dom = {d: c for d, c in dom.items() if d not in spec["domain_order"]}
    if bad_dom:
        errs.append(f"[{bid}] 未知考域: {bad_dom}")
    opt_range = range(4, 6) if bid == "clf-c02" else range(3, 7)
    for q in qs:
        s = q["seq"]
        letters = [k for k, _ in q["options"]]
        if len(q["options"]) not in opt_range:
            errs.append(f"[{bid}] #{s} 选项数 {len(q['options'])} 不在 {opt_range}")
        if letters != list("ABCDEF"[:len(letters)]):
            errs.append(f"[{bid}] #{s} 选项字母不连续: {letters}")
        for k, v in q["options"]:
            if not v.strip():
                errs.append(f"[{bid}] #{s} 选项 {k} 为空")
        if not q["answer"]:
            errs.append(f"[{bid}] #{s} answer 为空")
        for c in q["answer"]:
            if c not in letters:
                errs.append(f"[{bid}] #{s} answer {q['answer']} 不在选项 {letters}")
        if not q["stem"].strip():
            errs.append(f"[{bid}] #{s} stem 为空")
        if "explain" not in q:
            errs.append(f"[{bid}] #{s} 缺 explain")
        for f, t in [("stem", q["stem"]), ("explain", q["explain"])] + [("opt" + k, v) for k, v in q["options"]]:
            if re.search(r"</?(ul|ol|li|br|b|p|strong|span)[ >/]", t, re.I):
                warns.append(f"[{bid}] #{s} {f} HTML 残留")
            if t.count("（") != t.count("）") or t.count("(") != t.count(")"):
                warns.append(f"[{bid}] #{s} {f} 括号不配对")
            if re.search(f"[{CJK}] [{CJK}]", t):
                warns.append(f"[{bid}] #{s} {f} 汉字间空格")
            if re.search(f"[{CJK}][A-Za-z0-9]|[A-Za-z0-9][{CJK}]", t):
                warns.append(f"[{bid}] #{s} {f} 中英紧贴")
            if "  " in t:
                warns.append(f"[{bid}] #{s} {f} 双空格")
            if t != t.strip():
                warns.append(f"[{bid}] #{s} {f} 首尾空白")
    print("  考域分布:", {d: dom.get(d, 0) for d in spec["domain_order"]})
    print("  选项数:", dict(sorted(collections.Counter(len(q["options"]) for q in qs).items())))
    print("  多选:", sum(1 for q in qs if len(q["answer"]) > 1),
          "空解析:", [q["seq"] for q in qs if not q["explain"].strip()])
    if "--orig" in sys.argv and bid == "clf-c02":
        orig = json.load(open(sys.argv[sys.argv.index("--orig") + 1], encoding="utf-8"))
        if len(orig) == len(qs):
            for a, b in zip(orig, qs):
                for k in ("seq", "orig", "domain", "answer"):
                    if a[k] != b[k]:
                        errs.append(f"[{bid}] #{a['seq']} {k} 被改动: {a[k]!r} -> {b[k]!r}")

if warns:
    print(f"\n文本健康度提示 {len(warns)} 项（不阻断）：")
    for w in warns[:20]:
        print("  ~", w)
if errs:
    print(f"\n校验失败 {len(errs)} 项：")
    for e in errs[:40]:
        print("  -", e)
    sys.exit(1)
print("\n全部结构校验通过")
