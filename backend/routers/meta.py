# -*- coding: utf-8 -*-
"""路由：学习统计、考域、元数据与健康检查"""
import random, time, uuid
from datetime import datetime
from fastapi import APIRouter, HTTPException

from config import (
    APP_VERSION, QUESTIONS, QMAP, DOMAIN_NAMES,
    _norm, _question_public, _question_with_answer,
)
from db import _db, _now, _last_map
from models import (
    SubmitIn, ExamCreateIn, ExamSubmitIn, DeviceIn,
    RecordIdsIn, WrongClearIn, WrongRestoreIn, RecordsClearIn,
)

router = APIRouter()


@router.get("/api/domains")
def domains():
    """四大考域 + 各域题数"""
    dist = {}
    for q in QUESTIONS:
        d = q.get("domain", "D3")
        dist[d] = dist.get(d, 0) + 1
    return [{"code": d, "name": DOMAIN_NAMES[d], "count": dist.get(d, 0)}
            for d in ["D1", "D2", "D3", "D4"]]


@router.get("/api/meta")
def meta():
    dist = {}
    for q in QUESTIONS:
        d = q.get("domain", "D3")
        dist[d] = dist.get(d, 0) + 1
    return {"total": len(QUESTIONS),
            "single": sum(1 for q in QUESTIONS if len(q["answer"]) == 1),
            "multi": sum(1 for q in QUESTIONS if len(q["answer"]) > 1),
            "domains": dist}


@router.get("/health")
def health():
    """深度健康检查：题库已加载、数据库可读、版本信息。
    任一检查失败返回 503，便于监控/负载均衡判断服务是否真正可用。"""
    checks = {"status": "ok", "questions": len(QUESTIONS), "version": APP_VERSION}
    problems = []
    if len(QUESTIONS) == 0:
        problems.append("题库为空")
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
