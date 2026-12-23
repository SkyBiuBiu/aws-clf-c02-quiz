# -*- coding: utf-8 -*-
"""路由：错题本查询、掌握标记、清空与恢复（按当前题库隔离）"""
from fastapi import APIRouter, HTTPException

from bank_ctx import current_bank, get_bank_id
from config import _norm
from db import _db, _now, _wrong_rows
from models import WrongClearIn, WrongRestoreIn

router = APIRouter()


@router.get("/api/wrong")
def wrong(device_id: str, page: int = 1, size: int = 50, domain: str = ""):
    """错题本：每道题最近一次作答为错误的题（已标记掌握/最近答对的自动排除），支持按考域筛选"""
    bank = get_bank_id()
    qmap = current_bank()["qmap"]
    default_domain = current_bank()["default_domain"]
    page = max(1, page); size = min(200, max(1, size))
    with _db() as c:
        rows = _wrong_rows(c, device_id, bank, domain)
        total = len(rows)
        sliced = rows[(page - 1) * size: page * size]
        items = []
        for r in sliced:
            q = qmap.get(r["seq"], {})
            items.append({
                "seq": r["seq"], "stem": q.get("stem", ""),
                "domain": q.get("domain", default_domain),
                "multi": len(q.get("answer", "")) > 1,
                "user_answer": r["user_answer"], "correct_answer": r["correct_answer"],
                "wrong_cnt": r["wrong_cnt"], "last_wrong_at": r["created_at"],
            })
    return {"total": total, "page": page, "size": size, "items": items}


@router.get("/api/wrong/mastered")
def wrong_mastered(device_id: str, page: int = 1, size: int = 20, domain: str = ""):
    """已掌握列表：支持查看与取消掌握（取消后重新纳入错题本）"""
    bank = get_bank_id()
    qmap = current_bank()["qmap"]
    default_domain = current_bank()["default_domain"]
    page = max(1, page); size = min(100, max(1, size))
    with _db() as c:
        rows = c.execute(
            "SELECT seq, created_at FROM mastered WHERE bank_id=? AND device_id=? "
            "ORDER BY created_at DESC, seq", (bank, device_id)).fetchall()
    filtered = [r for r in rows
                if not domain or qmap.get(r["seq"], {}).get("domain", default_domain) == domain]
    total = len(filtered)
    sliced = filtered[(page - 1) * size: page * size]
    items = []
    for r in sliced:
        q = qmap.get(r["seq"], {})
        items.append({
            "seq": r["seq"], "stem": q.get("stem", ""),
            "domain": q.get("domain", default_domain),
            "multi": len(q.get("answer", "")) > 1,
            "correct_answer": _norm(q.get("answer", "")),
            "mastered_at": r["created_at"],
        })
    return {"total": total, "page": page, "size": size, "items": items}


@router.post("/api/wrong/clear")
def wrong_clear(inp: WrongClearIn):
    """清空当前题库错题本：把当前错题全部标记为已掌握（不删答题记录；可用 /api/wrong/restore 撤销）"""
    bank = get_bank_id()
    if not inp.device_id:
        raise HTTPException(400, "缺少 device_id")
    now = _now()
    with _db() as c:
        rows = _wrong_rows(c, inp.device_id, bank, inp.domain)
        seqs = [r["seq"] for r in rows]
        for s in seqs:
            c.execute(
                "INSERT OR REPLACE INTO mastered(bank_id,device_id,seq,created_at) VALUES(?,?,?,?)",
                (bank, inp.device_id, s, now))
    return {"ok": True, "cleared": len(seqs), "seqs": seqs}


@router.post("/api/wrong/restore")
def wrong_restore(inp: WrongRestoreIn):
    """撤销清空错题本：移除指定题目的已掌握标记，让其回到错题本"""
    bank = get_bank_id()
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
        n = c.execute(f"DELETE FROM mastered WHERE bank_id=? AND device_id=? AND seq IN ({qs})",
                      [bank, inp.device_id] + seqs).rowcount
    return {"ok": True, "restored": n}


@router.post("/api/wrong/master")
def wrong_master(inp: dict):
    """标记错题已掌握：写入 mastered 表，从当前题库错题本移除"""
    bank = get_bank_id()
    device_id = inp.get("device_id", "")
    seq = inp.get("seq")
    if not device_id or not seq:
        raise HTTPException(400, "缺少 device_id 或 seq")
    with _db() as c:
        c.execute(
            "INSERT OR REPLACE INTO mastered(bank_id,device_id,seq,created_at) VALUES(?,?,?,?)",
            (bank, device_id, seq, _now()))
    return {"ok": True}


@router.post("/api/wrong/unmaster")
def wrong_unmaster(inp: dict):
    """取消掌握标记：重新纳入当前题库错题本"""
    bank = get_bank_id()
    device_id = inp.get("device_id", "")
    seq = inp.get("seq")
    with _db() as c:
        c.execute("DELETE FROM mastered WHERE bank_id=? AND device_id=? AND seq=?",
                  (bank, device_id, seq))
    return {"ok": True}
