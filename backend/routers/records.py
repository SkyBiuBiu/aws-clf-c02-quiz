# -*- coding: utf-8 -*-
"""路由：答题记录查询与清理、学习统计（按当前题库隔离）"""
from fastapi import APIRouter, HTTPException

from bank_ctx import get_bank_id
from db import _db
from models import RecordIdsIn, RecordsClearIn

router = APIRouter()


@router.get("/api/records")
def records(device_id: str, page: int = 1, size: int = 20, mode: str = "", result: str = ""):
    """答题记录：按时间倒序，支持 mode(exam/practice) 与 result(1/0) 服务端筛选"""
    bank = get_bank_id()
    page = max(1, page); size = min(100, max(1, size))
    where = ["bank_id=?", "device_id=?"]
    args = [bank, device_id]
    if mode in ("exam", "practice"):
        where.append("mode=?"); args.append(mode)
    if result in ("0", "1"):
        where.append("is_correct=?"); args.append(int(result))
    w = " AND ".join(where)
    with _db() as c:
        total = c.execute(f"SELECT COUNT(*) FROM records WHERE {w}", args).fetchone()[0]
        rows = c.execute(
            f"SELECT id,seq,user_answer,correct_answer,is_correct,mode,exam_id,created_at FROM records "
            f"WHERE {w} ORDER BY id DESC LIMIT ? OFFSET ?",
            args + [size, (page - 1) * size]).fetchall()
    return {"total": total, "page": page, "size": size,
            "items": [dict(r) for r in rows]}


@router.post("/api/records/delete")
def records_delete(inp: RecordIdsIn):
    """按 id 批量删除答题记录（仅限本设备当前题库）"""
    bank = get_bank_id()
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
        n = c.execute(f"DELETE FROM records WHERE bank_id=? AND device_id=? AND id IN ({qs})",
                      [bank, inp.device_id] + ids).rowcount
    return {"ok": True, "deleted": n}


@router.post("/api/records/clear")
def records_clear(inp: RecordsClearIn):
    """清空当前题库答题记录：all=全部（同时清考试历史与错题掌握标记）/ exam / practice"""
    bank = get_bank_id()
    if inp.scope not in ("all", "exam", "practice"):
        raise HTTPException(400, "scope 只能是 all / exam / practice")
    with _db() as c:
        if inp.scope == "all":
            n = c.execute("DELETE FROM records WHERE bank_id=? AND device_id=?",
                          (bank, inp.device_id)).rowcount
            c.execute(
                "DELETE FROM exam_items WHERE exam_id IN "
                "(SELECT exam_id FROM exams WHERE bank_id=? AND device_id=?)",
                (bank, inp.device_id))
            c.execute("DELETE FROM exams WHERE bank_id=? AND device_id=?",
                      (bank, inp.device_id))
            c.execute("DELETE FROM mastered WHERE bank_id=? AND device_id=?",
                      (bank, inp.device_id))
        else:
            n = c.execute("DELETE FROM records WHERE bank_id=? AND device_id=? AND mode=?",
                          (bank, inp.device_id, inp.scope)).rowcount
    return {"ok": True, "deleted_records": n}


@router.get("/api/stats")
def stats(device_id: str):
    """学习统计（当前题库）"""
    bank = get_bank_id()
    with _db() as c:
        total = c.execute("SELECT COUNT(*) FROM records WHERE bank_id=? AND device_id=?",
                          (bank, device_id)).fetchone()[0]
        correct = c.execute("SELECT COUNT(*) FROM records WHERE bank_id=? AND device_id=? AND is_correct=1",
                            (bank, device_id)).fetchone()[0]
        unique = c.execute("SELECT COUNT(DISTINCT seq) FROM records WHERE bank_id=? AND device_id=?",
                           (bank, device_id)).fetchone()[0]
        wrong_now = c.execute(
            "SELECT COUNT(*) FROM records r WHERE r.bank_id=? AND r.device_id=? AND r.is_correct=0 "
            "AND r.id IN (SELECT MAX(id) FROM records WHERE bank_id=? AND device_id=? GROUP BY seq) "
            "AND NOT EXISTS (SELECT 1 FROM mastered m WHERE m.bank_id=r.bank_id "
            "AND m.device_id=r.device_id AND m.seq=r.seq)",
            (bank, device_id, bank, device_id)).fetchone()[0]
        exam_cnt = c.execute(
            "SELECT COUNT(*) FROM exams WHERE bank_id=? AND device_id=? AND submitted_at IS NOT NULL",
            (bank, device_id)).fetchone()[0]
        mastered = c.execute("SELECT COUNT(*) FROM mastered WHERE bank_id=? AND device_id=?",
                             (bank, device_id)).fetchone()[0]
    return {"bank": bank, "total": total, "correct": correct, "unique": unique,
            "wrong": wrong_now, "exams": exam_cnt, "wrong_mastered": mastered,
            "rate": round(correct / total * 100, 1) if total else 0.0}
