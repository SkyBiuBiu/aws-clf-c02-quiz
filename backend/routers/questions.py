# -*- coding: utf-8 -*-
"""路由：题目列表/详情、单题提交与即时判分"""
from fastapi import APIRouter, HTTPException

from bank_ctx import current_bank, get_bank_id
from config import _norm, _question_public
from db import _db, _last_map, _mastered_set, _now, _save_answer_record
from models import SubmitIn

router = APIRouter()


@router.get("/api/questions")
def list_questions(page: int = 1, size: int = 20, keyword: str = "",
                   status: str = "", domain: str = "", device_id: str = ""):
    """题目列表：分页 / 关键词 / 答题状态 / 考域筛选（按当前题库隔离）"""
    bank = get_bank_id()
    b = current_bank()
    page = max(1, page); size = min(200, max(1, size))
    answered = {}
    mastered = set()
    if device_id:
        with _db() as c:
            answered = _last_map(c, device_id, bank)
            mastered = _mastered_set(c, device_id, bank)
    kw = keyword.strip().lower()
    result = []
    for q in b["questions"]:
        if kw and kw not in q["stem"].lower():
            continue
        d = q.get("domain") or b["default_domain"]
        if domain and d != domain:
            continue
        st = answered.get(q["seq"])
        # 与错题本/统计统一口径：最近答错但已标记「已掌握」的不算当前错题
        qstatus = ("unanswered" if st is None
                   else ("correct" if st == 1 else ("mastered" if q["seq"] in mastered else "wrong")))
        if status and qstatus != status:
            continue
        result.append({
            "seq": q["seq"], "stem": q["stem"], "domain": d,
            "multi": len(q["answer"]) > 1,
            "option_count": len(q["options"]),
            "status": qstatus,
        })
    total = len(result)
    start = (page - 1) * size
    return {"total": total, "page": page, "size": size,
            "items": result[start:start + size]}


@router.get("/api/questions/{seq}")
def get_question(seq: int, device_id: str = ""):
    """题目详情：题干 + 选项（不含答案），附该设备在当前题库最近一次作答"""
    bank = get_bank_id()
    q = current_bank()["qmap"].get(seq)
    if not q:
        raise HTTPException(404, "题目不存在")
    last = None
    if device_id:
        with _db() as c:
            r = c.execute(
                "SELECT user_answer, is_correct FROM records WHERE bank_id=? AND device_id=? AND seq=? "
                "ORDER BY id DESC LIMIT 1", (bank, device_id, seq)).fetchone()
            if r:
                last = {"user_answer": r["user_answer"], "is_correct": bool(r["is_correct"])}
    out = _question_public(q)
    out["last"] = last
    return out


@router.post("/api/submit")
def submit(inp: SubmitIn):
    """单题提交：判分 + 落库 + 返回对错/正确答案/解析"""
    bank = get_bank_id()
    q = current_bank()["qmap"].get(inp.seq)
    if not q:
        raise HTTPException(404, "题目不存在")
    user = _norm(inp.answer)
    correct = _norm(q["answer"])
    ok = 1 if user == correct else 0
    with _db() as c:
        _save_answer_record(c, inp.device_id, inp.seq, user, correct, ok, inp.mode, None,
                            _now(), bank)
    return {"correct": bool(ok), "user_answer": user, "correct_answer": correct,
            "explain": q["explain"]}


@router.post("/api/check")
def check(inp: SubmitIn):
    """即时判分：只返回对错，不落库（交卷时统一落库）"""
    q = current_bank()["qmap"].get(inp.seq)
    if not q:
        raise HTTPException(404, "题目不存在")
    user = _norm(inp.answer)
    correct = _norm(q["answer"])
    return {"correct": bool(user) and user == correct, "user_answer": user,
            "correct_answer": correct, "explain": q["explain"],
            "empty": not user}
