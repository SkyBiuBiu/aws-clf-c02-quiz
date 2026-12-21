# -*- coding: utf-8 -*-
"""路由：答题记录查询与清理"""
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


@router.post("/api/records/delete")
def records_delete(inp: RecordIdsIn):
    """按 id 批量删除答题记录（仅限本设备）"""
    ids = []
    for i in inp.ids:
        try:
            ids.append(int(i))
        except (TypeError, ValueError):
            pass
    ids = ids[:1000]
    if not ids:
        raise HTTPException(400, "ids 不能为空")
    qs = ",".join("?" * len(ids))
    with _db() as c:
        n = c.execute(f"DELETE FROM records WHERE device_id=? AND id IN ({qs})",
                      [inp.device_id] + ids).rowcount
    return {"ok": True, "deleted": n}


@router.post("/api/records/clear")
def records_clear(inp: RecordsClearIn):
    """清空答题记录：all=全部（同时清考试历史与错题掌握标记）/ exam / practice"""
    if inp.scope not in ("all", "exam", "practice"):
        raise HTTPException(400, "scope 只能是 all / exam / practice")
    with _db() as c:
        if inp.scope == "all":
            n = c.execute("DELETE FROM records WHERE device_id=?", (inp.device_id,)).rowcount
            c.execute(
                "DELETE FROM exam_items WHERE exam_id IN (SELECT exam_id FROM exams WHERE device_id=?)",
                (inp.device_id,))
            c.execute("DELETE FROM exams WHERE device_id=?", (inp.device_id,))
            c.execute("DELETE FROM mastered WHERE device_id=?", (inp.device_id,))
        else:
            n = c.execute("DELETE FROM records WHERE device_id=? AND mode=?",
                          (inp.device_id, inp.scope)).rowcount
    return {"ok": True, "deleted_records": n}


@router.get("/api/stats")
def stats(device_id: str):
    """学习统计"""
    with _db() as c:
        total = c.execute("SELECT COUNT(*) FROM records WHERE device_id=?", (device_id,)).fetchone()[0]
        correct = c.execute("SELECT COUNT(*) FROM records WHERE device_id=? AND is_correct=1", (device_id,)).fetchone()[0]
        unique = c.execute("SELECT COUNT(DISTINCT seq) FROM records WHERE device_id=?", (device_id,)).fetchone()[0]
        wrong_now = c.execute(
            "SELECT COUNT(*) FROM records r WHERE r.device_id=? AND r.is_correct=0 AND r.id IN "
            "(SELECT MAX(id) FROM records WHERE device_id=? GROUP BY seq) "
            "AND NOT EXISTS (SELECT 1 FROM mastered m WHERE m.device_id=r.device_id AND m.seq=r.seq)",
            (device_id, device_id)).fetchone()[0]
        exam_cnt = c.execute("SELECT COUNT(*) FROM exams WHERE device_id=? AND submitted_at IS NOT NULL", (device_id,)).fetchone()[0]
        mastered = c.execute("SELECT COUNT(*) FROM mastered WHERE device_id=?", (device_id,)).fetchone()[0]
    return {"total": total, "correct": correct, "unique": unique,
            "wrong": wrong_now, "exams": exam_cnt, "wrong_mastered": mastered,
            "rate": round(correct / total * 100, 1) if total else 0.0}
