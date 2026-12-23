# -*- coding: utf-8 -*-
"""路由：题库清单、学习统计、考域、元数据与健康检查。"""
import hashlib
import json

from fastapi import APIRouter, HTTPException, Request, Response

from bank_ctx import current_bank
from banks.registry import BANK_IDS, bank_summary, domain_dist, domain_list, get_bank
from config import APP_VERSION
from db import _db

router = APIRouter()


def _cached_json(request: Request, payload) -> Response:
    """静态元数据的 JSON 响应：带 ETag，内容未变时 reload 返回 304（无响应体）。"""
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    etag = '"' + hashlib.md5(body).hexdigest()[:20] + '"'
    headers = {"ETag": etag, "Cache-Control": "public, max-age=0, must-revalidate"}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=headers)
    return Response(content=body, media_type="application/json; charset=utf-8", headers=headers)


@router.get("/api/banks")
def banks(request: Request):
    """公开题库清单：顶栏下拉、首屏渲染与切库缓存的数据源（字段与 /api/meta 对齐）"""
    return _cached_json(request, {"default": "clf-c02", "items": bank_summary()})


@router.get("/api/domains")
def domains(request: Request):
    """当前题库的考域 + 各域题数"""
    return _cached_json(request, domain_list(current_bank()))


@router.get("/api/meta")
def meta(request: Request):
    b = current_bank()
    qs = b["questions"]
    payload = {
        "bank": b["id"], "name": b["name"], "title": b["title"],
        "subtitle": b["subtitle"], "tagline": b["tagline"], "level": b["level"],
        "exam_questions": b["exam_questions"], "exam_minutes": b["exam_minutes"],
        "pass_score": b["pass_score"], "facts": b["facts"],
        "weights": b["weights"],
        "total": len(qs),
        "single": sum(1 for q in qs if len(q["answer"]) == 1),
        "multi": sum(1 for q in qs if len(q["answer"]) > 1),
        "domains": domain_dist(b),
        "domain_list": domain_list(b),
    }
    return _cached_json(request, payload)


@router.get("/health")
def health():
    """深度健康检查：全部题库已加载、数据库可读、版本信息。
    任一条件不满足返回 503，便于监控/负载均衡判断服务是否真正可用。"""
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
