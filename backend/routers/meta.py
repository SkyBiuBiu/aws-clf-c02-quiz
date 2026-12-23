# -*- coding: utf-8 -*-
"""路由：题库清单、学习统计、考域、元数据与健康检查"""
from fastapi import APIRouter, HTTPException

from bank_ctx import current_bank
from banks.registry import BANK_IDS, bank_summary, get_bank
from config import APP_VERSION
from db import _db

router = APIRouter()


@router.get("/api/banks")
def banks():
    """公开题库清单：供前端顶栏下拉切换使用"""
    return {"default": "clf-c02", "items": bank_summary()}


@router.get("/api/domains")
def domains():
    """当前题库的考域 + 各域题数"""
    b = current_bank()
    dist = {}
    for q in b["questions"]:
        d = q.get("domain") or b["default_domain"]
        dist[d] = dist.get(d, 0) + 1
    return [{"code": d, "name": b["domain_names"][d], "count": dist.get(d, 0),
             "pct": next((w["pct"] for w in b["weights"] if w["code"] == d), 0)}
            for d in b["domain_order"]]


@router.get("/api/meta")
def meta():
    b = current_bank()
    qs = b["questions"]
    dist = {}
    for q in qs:
        d = q.get("domain") or b["default_domain"]
        dist[d] = dist.get(d, 0) + 1
    return {"bank": b["id"], "name": b["name"], "title": b["title"],
            "subtitle": b["subtitle"], "tagline": b["tagline"], "level": b["level"],
            "exam_questions": b["exam_questions"], "exam_minutes": b["exam_minutes"],
            "pass_score": b["pass_score"], "facts": b["facts"],
            "weights": b["weights"],
            "total": len(qs),
            "single": sum(1 for q in qs if len(q["answer"]) == 1),
            "multi": sum(1 for q in qs if len(q["answer"]) > 1),
            "domains": dist}


@router.get("/health")
def health():
    """深度健康检查：全部题库已加载、数据库可读、版本信息。
    任一检查失败返回 503，便于监控/负载均衡判断服务是否真正可用。"""
    sizes = {bid: len(get_bank(bid)["questions"]) for bid in BANK_IDS}
    checks = {"status": "ok", "questions": sizes.get("clf-c02", 0),
              "banks": sizes, "version": APP_VERSION}
    problems = []
    if any(n == 0 for n in sizes.values()):
        problems.append("存在空题库")
    try:
        with _db() as c:
            c.execute("SELECT 1").fetchone()
        checks["database"] = "ok"
    except Exception as e:
        checks["database"] = "error"
        problems.append(f"数据库不可读: {e}")
    if problems:
        checks["status"] = "error"
        checks["problems"] = problems
        raise HTTPException(503, detail=checks)
    return checks
