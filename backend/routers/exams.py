# -*- coding: utf-8 -*-
"""路由：组卷、取卷、交卷、考试历史与详情（按当前题库隔离）"""
import random
import time
import uuid
from datetime import datetime

from fastapi import APIRouter, HTTPException

from bank_ctx import current_bank, get_bank_id
from config import EXAM_CHUNK_SIZE, _norm, _question_public, _question_with_answer
from db import _db, _last_map, _now, _save_answer_record
from models import ExamAnswerIn, ExamCreateIn, ExamSubmitIn, DeviceIn

router = APIRouter()


def _serialize_question(q: dict, mode: str) -> dict:
    """统一按模式序列化：背题/练习含答案与解析（供本地即时判分/背题展示），考试模式不含答案"""
    return _question_with_answer(q) if mode in ("recite", "practice") else _question_public(q)


def _exam_payload(exam, seqs: list, mode: str, offset: int = 0):
    """分片返回题目：只下发 offset 起始的 EXAM_CHUNK_SIZE 题，其余由分片接口按需获取"""
    chunk_seqs = seqs[offset:offset + EXAM_CHUNK_SIZE]
    qmap = current_bank()["qmap"]
    questions = [_serialize_question(qmap[s], mode) for s in chunk_seqs if s in qmap]
    return {"seqs": seqs, "chunk_size": EXAM_CHUNK_SIZE, "offset": offset, "questions": questions}


@router.post("/api/exam/create")
def exam_create(inp: ExamCreateIn):
    """创建试卷：范围/考域/顺序/只刷未做/只刷错题。
    背题/练习模式返回题目（含答案与解析，供即时反馈），考试模式不含答案，落 exams/exam_items"""
    bank = get_bank_id()
    b = current_bank()
    qmap = b["qmap"]
    mode = inp.mode if inp.mode in ("exam", "practice", "recite") else "exam"
    is_recite = mode == "recite"
    now = _now()
    now_epoch = int(time.time())
    limit_min = 0 if is_recite else max(0, int(inp.limit_min or 0))
    expires_at = now_epoch + limit_min * 60 if limit_min > 0 else None

    with _db() as c:
        if inp.seqs:
            # 指定题号（错题重练）：按给定顺序，过滤掉不存在或已掌握的题
            mastered = {r["seq"] for r in c.execute(
                "SELECT seq FROM mastered WHERE bank_id=? AND device_id=?", (bank, inp.device_id))}
            picked = [qmap[s] for s in inp.seqs if s in qmap and s not in mastered]
            order = "given"
            only = "seqs"
            scope = inp.scope or "错题重练"
        else:
            pool = [q for q in b["questions"] if not inp.domain or q.get("domain") == inp.domain]
            only = inp.only if inp.only in ("unanswered", "wrong") else "all"
            if only != "all":
                last = _last_map(c, inp.device_id, bank)
                if only == "unanswered":
                    pool = [q for q in pool if q["seq"] not in last]
                else:
                    mastered = {r["seq"] for r in c.execute(
                        "SELECT seq FROM mastered WHERE bank_id=? AND device_id=?", (bank, inp.device_id))}
                    pool = [q for q in pool if last.get(q["seq"]) == 0 and q["seq"] not in mastered]
            if not pool:
                raise HTTPException(400, "当前筛选条件下没有可组卷的题目")
            count = inp.count if inp.count > 0 else len(pool)
            count = min(max(1, count), len(pool))
            if inp.order == "seq":
                picked = sorted(pool, key=lambda q: q["seq"])[:count]
                order = "seq"
            else:
                picked = random.sample(pool, count)
                order = "random"
            base = ("全部" if only == "all" else ("全部未作答" if only == "unanswered" else "全部错题")) \
                if inp.count == 0 else f"{count}题"
            parts = [base]
            if inp.domain:
                parts.append(inp.domain)
            if inp.count != 0:
                if only == "unanswered":
                    parts.append("未作答")
                elif only == "wrong":
                    parts.append("错题")
            parts.append("顺序" if order == "seq" else "乱序")
            scope = " · ".join(parts)

        if not picked:
            raise HTTPException(400, "没有可组卷的题目")
        count = len(picked)
        exam_id = uuid.uuid4().hex
        c.execute(
            "INSERT INTO exams(bank_id,exam_id,device_id,scope,mode,total,duration_sec,limit_min,started_at,expires_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?)",
            (bank, exam_id, inp.device_id, scope, mode, count, 0,
             limit_min if limit_min > 0 else None, now, expires_at))
        for q in picked:
            c.execute(
                "INSERT INTO exam_items(exam_id,seq,correct_answer) VALUES(?,?,?)",
                (exam_id, q["seq"], _norm(q["answer"])))

    seqs = [q["seq"] for q in picked]
    result = {
        "exam_id": exam_id, "bank": bank, "mode": mode, "total": count,
        "limit_min": limit_min if limit_min > 0 else None,
        "domain": inp.domain, "order": order, "only": only, "scope": scope,
        "started_at": now, "expires_at": expires_at,
    }
    result.update(_exam_payload(None, seqs, mode, 0))
    return result


@router.get("/api/exam/{exam_id}/questions")
def exam_questions(exam_id: str, device_id: str, offset: int = 0, limit: int = EXAM_CHUNK_SIZE):
    """按偏移分片取题（稀疏加载/离线缓存用）：背题/练习含答案与解析，考试模式不含答案"""
    bank = get_bank_id()
    offset = max(0, int(offset))
    limit = min(50, max(1, int(limit)))
    with _db() as c:
        exam = c.execute("SELECT * FROM exams WHERE bank_id=? AND exam_id=?", (bank, exam_id)).fetchone()
        if not exam:
            raise HTTPException(404, "试卷不存在")
        if exam["device_id"] != device_id:
            raise HTTPException(403, "设备不匹配")
        rows = c.execute(
            "SELECT seq FROM exam_items WHERE exam_id=? ORDER BY rowid LIMIT ? OFFSET ?",
            (exam_id, limit, offset)).fetchall()
        total = exam["total"]
    qmap = current_bank()["qmap"]
    questions = [_serialize_question(qmap[r["seq"]], exam["mode"])
                 for r in rows if r["seq"] in qmap]
    return {"exam_id": exam_id, "bank": bank, "mode": exam["mode"], "offset": offset,
            "limit": limit, "total": total, "questions": questions}


@router.get("/api/exam/{exam_id}/paper")
def exam_paper(exam_id: str, device_id: str):
    """取回未交卷试卷（刷新/关闭页面后恢复答题用）：结构同 create（元数据 + seqs + 首片题目）；
    背题/练习模式含答案与解析，考试模式不含答案"""
    bank = get_bank_id()
    with _db() as c:
        exam = c.execute("SELECT * FROM exams WHERE bank_id=? AND exam_id=?", (bank, exam_id)).fetchone()
        if not exam:
            raise HTTPException(404, "试卷不存在")
        if exam["device_id"] != device_id:
            raise HTTPException(403, "设备不匹配")
        if exam["submitted_at"]:
            raise HTTPException(400, "该试卷已提交")
        rows = c.execute(
            "SELECT seq FROM exam_items WHERE exam_id=? ORDER BY rowid", (exam_id,)).fetchall()
    qmap = current_bank()["qmap"]
    seqs = [r["seq"] for r in rows if r["seq"] in qmap]
    result = {
        "exam_id": exam_id, "bank": bank, "mode": exam["mode"], "total": exam["total"],
        "limit_min": exam["limit_min"], "domain": "",
        "scope": exam["scope"],
        "started_at": exam["started_at"], "expires_at": exam["expires_at"],
    }
    result.update(_exam_payload(exam, seqs, exam["mode"], 0))
    return result


@router.post("/api/exam/answer")
def exam_answer(inp: ExamAnswerIn):
    """练习模式逐题落库（幂等，支持离线队列重试）：
    - 已作答：写入/更新 records，答错同步清除 mastered 标记（可回流错题本）；
    - 仅查看解析（未作答，viewed_explain=True）：只标记 exam_items.viewed_explain，
      不写入 records、不计入错题本。"""
    bank = get_bank_id()
    with _db() as c:
        exam = c.execute("SELECT * FROM exams WHERE bank_id=? AND exam_id=?", (bank, inp.exam_id)).fetchone()
        if not exam:
            raise HTTPException(404, "试卷不存在")
        if exam["device_id"] != inp.device_id:
            raise HTTPException(403, "设备不匹配")
        if exam["submitted_at"]:
            raise HTTPException(400, "该试卷已提交")
        if exam["mode"] != "practice":
            raise HTTPException(400, "仅练习模式支持逐题保存")
        item = c.execute(
            "SELECT seq,correct_answer FROM exam_items WHERE exam_id=? AND seq=?",
            (inp.exam_id, inp.seq)).fetchone()
        if not item:
            raise HTTPException(404, "题目不在本试卷中")
        user = _norm(inp.answer)
        correct = item["correct_answer"]
        ok = 1 if user and user == correct else 0
        if user:
            c.execute(
                "UPDATE exam_items SET user_answer=?,is_correct=?,viewed_explain=? WHERE exam_id=? AND seq=?",
                (user, ok, 1 if inp.viewed_explain else 0, inp.exam_id, inp.seq))
            _save_answer_record(c, inp.device_id, inp.seq, user, correct, ok,
                                "practice", inp.exam_id, _now(), bank)
        elif inp.viewed_explain:
            c.execute(
                "UPDATE exam_items SET user_answer='',is_correct=0,viewed_explain=1 WHERE exam_id=? AND seq=?",
                (inp.exam_id, inp.seq))
            c.execute("DELETE FROM records WHERE bank_id=? AND device_id=? AND exam_id=? AND seq=?",
                      (bank, inp.device_id, inp.exam_id, inp.seq))
        else:
            c.execute(
                "UPDATE exam_items SET user_answer='',is_correct=NULL,viewed_explain=0 WHERE exam_id=? AND seq=?",
                (inp.exam_id, inp.seq))
            c.execute("DELETE FROM records WHERE bank_id=? AND device_id=? AND exam_id=? AND seq=?",
                      (bank, inp.device_id, inp.exam_id, inp.seq))
    return {"ok": True, "seq": inp.seq, "correct": bool(ok), "user_answer": user,
            "correct_answer": correct, "viewed_explain": bool(inp.viewed_explain),
            "empty": not user}


@router.post("/api/exam/submit")
def exam_submit(inp: ExamSubmitIn):
    """交卷：批量判分 + 落库 + 返回成绩单（含每题解析）"""
    bank = get_bank_id()
    with _db() as c:
        exam = c.execute("SELECT * FROM exams WHERE bank_id=? AND exam_id=?", (bank, inp.exam_id)).fetchone()
        if not exam:
            raise HTTPException(404, "试卷不存在")
        if exam["device_id"] != inp.device_id:
            raise HTTPException(403, "设备不匹配")
        if exam["mode"] == "recite":
            raise HTTPException(400, "背题模式无需提交试卷")
        if exam["submitted_at"]:
            raise HTTPException(400, "该试卷已提交")

        ans_map = {}
        for a in inp.answers:
            ans_map[int(a.get("seq", 0))] = _norm(str(a.get("answer", "")))

        items = c.execute(
            "SELECT seq,correct_answer FROM exam_items WHERE exam_id=? ORDER BY rowid",
            (inp.exam_id,)).fetchall()
        now_dt = datetime.now()
        submitted_at = now_dt.strftime("%Y-%m-%d %H:%M:%S")
        started_dt = datetime.strptime(exam["started_at"], "%Y-%m-%d %H:%M:%S")
        duration = max(0, int((now_dt - started_dt).total_seconds()))
        rec_mode = exam["mode"] if exam["mode"] in ("exam", "practice") else "exam"
        qmap = current_bank()["qmap"]

        correct_cnt = 0
        results = []
        for it in items:
            seq = it["seq"]
            user = ans_map.get(seq, "")
            correct = it["correct_answer"]
            ok = 1 if user and user == correct else 0
            correct_cnt += ok
            c.execute(
                "UPDATE exam_items SET user_answer=?,is_correct=? WHERE exam_id=? AND seq=?",
                (user, ok, inp.exam_id, seq))
            if user:
                # 已作答题写入 records（同卷同题幂等），答错同步清除「已掌握」使其回到错题本
                _save_answer_record(c, inp.device_id, seq, user, correct, ok,
                                    rec_mode, inp.exam_id, submitted_at, bank)
            else:
                # 未作答：仅计 0 分，不写入 records、不进入错题本；清理可能存在的旧同步记录
                c.execute(
                    "DELETE FROM records WHERE bank_id=? AND device_id=? AND exam_id=? AND seq=?",
                    (bank, inp.device_id, inp.exam_id, seq))
            q = qmap.get(seq, {})
            results.append({
                "seq": seq, "user_answer": user, "correct_answer": correct,
                "correct": bool(ok), "explain": q.get("explain", ""),
                "stem": q.get("stem", ""),
                "domain": q.get("domain", current_bank()["default_domain"]),
                "multi": len(correct) > 1,
                "options": [{"label": L, "text": t} for L, t in q.get("options", [])],
            })

        c.execute(
            "UPDATE exams SET correct=?,duration_sec=?,submitted_at=? WHERE exam_id=?",
            (correct_cnt, duration, submitted_at, inp.exam_id))

    total = exam["total"]
    rate = round(correct_cnt / total * 100, 1) if total else 0.0
    return {
        "exam_id": inp.exam_id, "bank": bank, "total": total, "correct": correct_cnt,
        "rate": rate, "passed": rate >= 70.0,
        "duration_sec": duration, "submitted_at": submitted_at,
        "results": results,
    }


@router.get("/api/exams")
def exams(device_id: str, page: int = 1, size: int = 20):
    """考试历史列表（只含当前题库已交卷的，未交卷/已放弃的不出现）"""
    bank = get_bank_id()
    page = max(1, page); size = min(100, max(1, size))
    with _db() as c:
        total = c.execute("SELECT COUNT(*) FROM exams WHERE bank_id=? AND device_id=? "
                          "AND submitted_at IS NOT NULL AND mode != 'recite'",
                          (bank, device_id)).fetchone()[0]
        rows = c.execute(
            "SELECT exam_id,scope,mode,total,correct,duration_sec,limit_min,started_at,submitted_at "
            "FROM exams WHERE bank_id=? AND device_id=? AND submitted_at IS NOT NULL AND mode != 'recite' "
            "ORDER BY submitted_at DESC, rowid DESC LIMIT ? OFFSET ?",
            (bank, device_id, size, (page - 1) * size)).fetchall()
    return {"total": total, "page": page, "size": size, "items": [dict(r) for r in rows]}


@router.delete("/api/exams/{exam_id}")
def exam_delete(exam_id: str, device_id: str):
    """删除一次历史考试：连带删除它产生的答题记录（records.exam_id 关联）"""
    bank = get_bank_id()
    with _db() as c:
        row = c.execute("SELECT device_id FROM exams WHERE bank_id=? AND exam_id=?",
                        (bank, exam_id)).fetchone()
        if not row:
            raise HTTPException(404, "试卷不存在")
        if row["device_id"] != device_id:
            raise HTTPException(403, "设备不匹配")
        rec_del = c.execute(
            "DELETE FROM records WHERE bank_id=? AND device_id=? AND exam_id=?",
            (bank, device_id, exam_id)).rowcount
        c.execute("DELETE FROM exam_items WHERE exam_id=?", (exam_id,))
        c.execute("DELETE FROM exams WHERE exam_id=?", (exam_id,))
    return {"ok": True, "deleted_records": rec_del}


@router.post("/api/exams/clear")
def exams_clear(inp: DeviceIn):
    """清空当前题库该设备全部历史考试：连带删除对应答题记录"""
    bank = get_bank_id()
    with _db() as c:
        rec_del = c.execute(
            "DELETE FROM records WHERE bank_id=? AND device_id=? AND (exam_id IN "
            "(SELECT exam_id FROM exams WHERE bank_id=? AND device_id=?) OR (mode='exam' AND exam_id IS NULL))",
            (bank, inp.device_id, bank, inp.device_id)).rowcount
        c.execute(
            "DELETE FROM exam_items WHERE exam_id IN "
            "(SELECT exam_id FROM exams WHERE bank_id=? AND device_id=?)",
            (bank, inp.device_id))
        n = c.execute("DELETE FROM exams WHERE bank_id=? AND device_id=?",
                      (bank, inp.device_id)).rowcount
    return {"ok": True, "deleted_exams": n, "deleted_records": rec_del}


@router.get("/api/exams/{exam_id}")
def exam_detail(exam_id: str, device_id: str):
    """某次考试详情：每题作答 + 对错（仅已交卷）"""
    bank = get_bank_id()
    with _db() as c:
        exam = c.execute("SELECT * FROM exams WHERE bank_id=? AND exam_id=?", (bank, exam_id)).fetchone()
        if not exam:
            raise HTTPException(404, "试卷不存在")
        if exam["device_id"] != device_id:
            raise HTTPException(403, "设备不匹配")
        if not exam["submitted_at"]:
            raise HTTPException(400, "该试卷尚未交卷")
        rows = c.execute(
            "SELECT seq,user_answer,correct_answer,is_correct FROM exam_items WHERE exam_id=? ORDER BY rowid",
            (exam_id,)).fetchall()
    qmap = current_bank()["qmap"]
    items = []
    for r in rows:
        d = dict(r)
        q = qmap.get(d["seq"], {})
        d["stem"] = q.get("stem", "")
        d["explain"] = q.get("explain", "")
        d["domain"] = q.get("domain", current_bank()["default_domain"])
        d["options"] = [{"label": L, "text": t} for L, t in q.get("options", [])]
        if q.get("images"):
            d["images"] = q["images"]
        items.append(d)
    return {"exam": dict(exam), "items": items}
