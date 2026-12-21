# -*- coding: utf-8 -*-
"""路由：错题本查询、掌握标记、清空与恢复"""
import random, time, uuid
from datetime import datetime
from fastapi import APIRouter, HTTPException

from config import (
    APP_VERSION, QUESTIONS, QMAP, DOMAIN_NAMES,
    _norm, _question_public, _question_with_answer,
)
from db import _db, _now, _last_map, _mastered_set
from models import (
    SubmitIn, ExamCreateIn, ExamSubmitIn, DeviceIn,
    RecordIdsIn, WrongClearIn, WrongRestoreIn, RecordsClearIn,
)

router = APIRouter()


def _wrong_rows(c, device_id: str, domain: str = ""):
    """当前错题集合：每道题最近一次作答为错误、且未标记已掌握"""
    rows = c.execute(
        "SELECT r.seq, r.user_answer, r.correct_answer, r.created_at, "
        "(SELECT COUNT(*) FROM records x WHERE x.device_id=r.device_id AND x.seq=r.seq AND x.is_correct=0) AS wrong_cnt "
        "FROM records r WHERE r.device_id=? AND r.is_correct=0 AND r.id IN "
        "(SELECT MAX(id) FROM records WHERE device_id=? GROUP BY seq) "
        "AND NOT EXISTS (SELECT 1 FROM mastered m WHERE m.device_id=r.device_id AND m.seq=r.seq) "
        "ORDER BY wrong_cnt DESC, r.id DESC",
        (device_id, device_id)).fetchall()
    if domain:
        rows = [r for r in rows if QMAP.get(r["seq"], {}).get("domain", "D3") == domain]
    return rows


@router.get("/api/wrong")
def wrong(device_id: str, page: int = 1, size: int = 50, domain: str = ""):
    """错题本：每道题最近一次作答为错误的题（已标记掌握/最近答对的自动排除），支持按考域筛选"""
    page = max(1, page); size = min(200, max(1, size))
    with _db() as c:
        rows = _wrong_rows(c, device_id, domain)
        total = len(rows)
        sliced = rows[(page - 1) * size: page * size]
        items = []
        for r in sliced:
            q = QMAP.get(r["seq"], {})
            items.append({
                "seq": r["seq"], "stem": q.get("stem", ""),
                "domain": q.get("domain", "D3"),
                "multi": len(q.get("answer", "")) > 1,
                "user_answer": r["user_answer"], "correct_answer": r["correct_answer"],
                "wrong_cnt": r["wrong_cnt"], "last_wrong_at": r["created_at"],
            })
    return {"total": total, "page": page, "size": size, "items": items}


@router.get("/api/wrong/mastered")
def wrong_mastered(device_id: str, page: int = 1, size: int = 20, domain: str = ""):
    """已掌握列表：支持查看与取消掌握（取消后重新纳入错题本）"""
    page = max(1, page); size = min(100, max(1, size))
    with _db() as c:
        rows = c.execute(
            "SELECT seq, created_at FROM mastered WHERE device_id=? ORDER BY created_at DESC, seq",
            (device_id,)).fetchall()
    filtered = [r for r in rows
                if not domain or QMAP.get(r["seq"], {}).get("domain", "D3") == domain]
    total = len(filtered)
    sliced = filtered[(page - 1) * size: page * size]
    items = []
    for r in sliced:
        q = QMAP.get(r["seq"], {})
        items.append({
            "seq": r["seq"], "stem": q.get("stem", ""),
            "domain": q.get("domain", "D3"),
            "multi": len(q.get("answer", "")) > 1,
            "correct_answer": _norm(q.get("answer", "")),
            "mastered_at": r["created_at"],
        })
    return {"total": total, "page": page, "size": size, "items": items}


@router.post("/api/wrong/clear")
def wrong_clear(inp: WrongClearIn):
    """清空错题本：把当前错题全部标记为已掌握（不删答题记录；可用 /api/wrong/restore 撤销）"""
    if not inp.device_id:
        raise HTTPException(400, "缺少 device_id")
    now = _now()
    with _db() as c:
        rows = _wrong_rows(c, inp.device_id, inp.domain)
        seqs = [r["seq"] for r in rows]
        for s in seqs:
            c.execute(
                "INSERT OR REPLACE INTO mastered(device_id,seq,created_at) VALUES(?,?,?)",
                (inp.device_id, s, now))
    return {"ok": True, "cleared": len(seqs), "seqs": seqs}


@router.post("/api/wrong/restore")
def wrong_restore(inp: WrongRestoreIn):
    """撤销清空错题本：移除指定题目的已掌握标记，让其回到错题本"""
    seqs = []
    for s in inp.seqs:
        try:
            seqs.append(int(s))
        except (TypeError, ValueError):
            pass
    seqs = seqs[:1000]
    if not seqs:
        raise HTTPException(400, "seqs 不能为空")
    qs = ",".join("?" * len(seqs))
    with _db() as c:
        n = c.execute(f"DELETE FROM mastered WHERE device_id=? AND seq IN ({qs})",
                      [inp.device_id] + seqs).rowcount
    return {"ok": True, "restored": n}


@router.post("/api/wrong/master")
def wrong_master(inp: dict):
    """标记错题已掌握：写入 mastered 表，从错题本移除"""
    device_id = inp.get("device_id", "")
    seq = inp.get("seq")
    if not device_id or not seq:
        raise HTTPException(400, "缺少 device_id 或 seq")
    with _db() as c:
        c.execute(
            "INSERT OR REPLACE INTO mastered(device_id,seq,created_at) VALUES(?,?,?)",
            (device_id, seq, _now()))
    return {"ok": True}


@router.post("/api/wrong/unmaster")
def wrong_unmaster(inp: dict):
    """取消掌握标记：重新纳入错题本"""
    device_id = inp.get("device_id", "")
    seq = inp.get("seq")
    with _db() as c:
        c.execute("DELETE FROM mastered WHERE device_id=? AND seq=?", (device_id, seq))
    return {"ok": True}


@router.get("/api/records")
def records(device_id: str, page: int = 1, size: int = 20, mode: str = "", result: str = ""):
    """答题记录：按时间倒序，支持 mode(exam/practice) 与 result(1/0) 服务端筛选"""
    page = max(1, page); size = min(100, max(1, size))
    where = ["device_id=?"]
    args = [device_id]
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
