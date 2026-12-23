# -*- coding: utf-8 -*-
"""题库注册表：集中声明各认证题库的元信息、考域与数据文件。

新增题库只需：
1) 在 BANKS 增加一条声明并把题目 JSON 放到指定 file；
2) 前端 /api/banks 会自动列出，无需改前端代码。
"""
import json
from collections import OrderedDict
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent

BANKS = OrderedDict([
    ("clf-c02", {
        "id": "clf-c02",
        "name": "AWS CLF-C02",
        "title": "AWS 认证云从业者",
        "subtitle": "Cloud Practitioner",
        "tagline": "AWS 认证云从业者备考 · 覆盖 4 大考域，支持全真模拟与专项练习。",
        "level": "Foundational 基础级",
        "exam_questions": 65,
        "exam_minutes": 90,
        "pass_score": 700,
        "facts": [
            {"n": "65", "unit": "题", "note": "（50 计分 + 15 不计分）"},
            {"n": "90", "unit": "分钟", "note": ""},
            {"n": "700", "unit": "/ 1000 分及格", "note": "（约 70%）"},
        ],
        "file": BASE / "questions.json",
        "domain_order": ["D1", "D2", "D3", "D4"],
        "domain_names": {
            "D1": "云概念 Cloud Concepts",
            "D2": "安全与合规 Security & Compliance",
            "D3": "云技术与服务 Cloud Technology & Services",
            "D4": "计费、定价与支持 Billing, Pricing & Support",
        },
        "weights": [
            {"code": "D1", "name": "云概念", "pct": 24},
            {"code": "D2", "name": "安全与合规", "pct": 30},
            {"code": "D3", "name": "云技术和服务", "pct": 34},
            {"code": "D4", "name": "计费、定价与支持", "pct": 12},
        ],
    }),
    ("soa-c03", {
        "id": "soa-c03",
        "name": "AWS SOA-C03",
        "title": "AWS 认证 CloudOps 工程师",
        "subtitle": "CloudOps Engineer - Associate",
        "tagline": "AWS 认证 CloudOps 工程师备考 · 覆盖 5 大考域，支持全真模拟与专项练习。",
        "level": "Associate 助理级",
        "exam_questions": 65,
        "exam_minutes": 130,
        "pass_score": 720,
        "facts": [
            {"n": "65", "unit": "题", "note": "（50 计分 + 15 不计分）"},
            {"n": "130", "unit": "分钟", "note": ""},
            {"n": "720", "unit": "/ 1000 分及格", "note": "（约 70%）"},
        ],
        "file": BASE / "banks" / "soa-c03.json",
        "domain_order": ["S1", "S2", "S3", "S4", "S5"],
        "domain_names": {
            "S1": "监控、日志记录、分析、修复和性能优化",
            "S2": "可靠性和业务连续性",
            "S3": "部署、预置和自动化",
            "S4": "安全性与合规性",
            "S5": "联网和内容分发",
        },
        "weights": [
            {"code": "S1", "name": "监控、日志记录、分析、修复和性能优化", "pct": 22},
            {"code": "S2", "name": "可靠性和业务连续性", "pct": 22},
            {"code": "S3", "name": "部署、预置和自动化", "pct": 22},
            {"code": "S4", "name": "安全性与合规性", "pct": 16},
            {"code": "S5", "name": "联网和内容分发", "pct": 18},
        ],
    }),
])

DEFAULT_BANK = "clf-c02"
BANK_IDS = tuple(BANKS.keys())

_CACHE = {}


def get_bank(bank_id: str = DEFAULT_BANK) -> dict:
    """返回指定题库的运行时对象：配置 + QUESTIONS + QMAP + default_domain。"""
    bid = bank_id if bank_id in BANKS else DEFAULT_BANK
    if bid not in _CACHE:
        spec = BANKS[bid]
        questions = json.loads(spec["file"].read_text(encoding="utf-8"))
        _CACHE[bid] = {
            **spec,
            "questions": questions,
            "qmap": {q["seq"]: q for q in questions},
            "default_domain": spec["domain_order"][len(spec["domain_order"]) // 2],
        }
    return _CACHE[bid]


def domain_dist(bank: dict) -> dict:
    """各考域题数分布：{code: count}。"""
    dist = {}
    for q in bank["questions"]:
        d = q.get("domain") or bank["default_domain"]
        dist[d] = dist.get(d, 0) + 1
    return dist


def domain_list(bank: dict) -> list:
    """考域明细列表（按官方顺序）：[{code, name, count, pct}]。"""
    dist = domain_dist(bank)
    return [{"code": d, "name": bank["domain_names"][d], "count": dist.get(d, 0),
             "pct": next((w["pct"] for w in bank["weights"] if w["code"] == d), 0)}
            for d in bank["domain_order"]]


def bank_summary() -> list:
    """供 /api/banks 使用的公开题库清单：字段与 /api/meta 对齐，
    前端一份清单即可渲染顶栏与各页元信息，切库无需等待额外请求。"""
    out = []
    for spec in BANKS.values():
        b = get_bank(spec["id"])
        qs = b["questions"]
        out.append({
            "id": b["id"], "name": b["name"], "title": b["title"],
            "subtitle": b["subtitle"], "tagline": b["tagline"], "level": b["level"],
            "exam_questions": b["exam_questions"], "exam_minutes": b["exam_minutes"],
            "pass_score": b["pass_score"], "facts": b["facts"],
            "total": len(qs),
            "single": sum(1 for q in qs if len(q["answer"]) == 1),
            "multi": sum(1 for q in qs if len(q["answer"]) > 1),
            "domains": domain_dist(b),
            "domain_list": domain_list(b),
            "domain_count": len(b["domain_order"]),
            "weights": b["weights"],
        })
    return out
