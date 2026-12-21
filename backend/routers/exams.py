# -*- coding: utf-8 -*-
"""路由：组卷、取卷、交卷、考试历史与详情"""
import random, time, uuid
from datetime import datetime
from fastapi import APIRouter, HTTPException

from config import (
    APP_VERSION, QUESTIONS, QMAP, DOMAIN_NAMES,
    _norm, _question_public, _question_with_answer,
)
from db import _db, _now, _last_map, _save_answer_record
from models import (
    SubmitIn, ExamCreateIn, ExamSubmitIn, DeviceIn,
    RecordIdsIn, WrongClearIn, WrongRestoreIn, RecordsClearIn,
)

router = APIRouter()


@router.post("/api/exam/create")
def exam_create(inp: ExamCreateIn):
    """创建试卷：范围/考域/顺序/只刷未做/只刷错题。
    背题/练习模式返回题目（含答案与解析，供即时反馈），考试模式不含答案，落 exams/exam_items"""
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
                "SELECT seq FROM mastered WHERE device_id=?", (inp.device_id,))}
            picked = [QMAP[s] for s in inp.seqs if s in QMAP and s not in mastered]
            order = "given"
            only = "seqs"
            scope = inp.scope or "错题重练"
        else:
            pool = [q for q in QUESTIONS if not inp.domain or q.get("domain") == inp.domain]
            only = inp.only if inp.only in ("unanswered", "wrong") else "all"
            if only != "all":
                last = _last_map(c, inp.device_id)
                if only == "unanswered":
                    pool = [q for q in pool if q["seq"] not in last]
                else:
                    mastered = {r["seq"] for r in c.execute(
                        "SELECT seq FROM mastered WHERE device_id=?", (inp.device_id,))}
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
            "INSERT INTO exams(exam_id,device_id,scope,mode,total,duration_sec,limit_min,started_at,expires_at) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            (exam_id, inp.device_id, scope, mode, count, 0,
             limit_min if limit_min > 0 else None, now, expires_at))
        for q in picked:
            c.execute(
                "INSERT INTO exam_items(exam_id,seq,correct_answer) VALUES(?,?,?)",
                (exam_id, q["seq"], _norm(q["answer"])))

    return {
        "exam_id": exam_id, "mode": mode, "total": count,
        "limit_min": limit_min if limit_min > 0 else None,
        "domain": inp.domain, "order": order, "only": only, "scope": scope,
        "started_at": now, "expires_at": expires_at,
        "questions": [(_question_with_answer(q) if mode in ("recite", "practice") else _question_public(q)) for q in picked],
    }


@router.get("/api/exam/{exam_id}/paper")
def exam_paper(exam_id: str, device_id: str):
    """取回未交卷试卷（刷新/关闭页面后恢复答题用）：结构同 create；
    背题/练习模式含答案与解析，考试模式不含答案"""
    with _db() as c:
        exam = c.execute("SELECT * FROM exams WHERE exam_id=?", (exam_id,)).fetchone()
        if not exam:
            raise HTTPException(404, "试卷不存在")
        if exam["device_id"] != device_id:
            raise HTTPException(403, "设备不匹配")
        if exam["submitted_at"]:
            raise HTTPException(400, "该试卷已提交")
        rows = c.execute(
            "SELECT seq FROM exam_items WHERE exam_id=? ORDER BY rowid", (exam_id,)).fetchall()
    picked = [QMAP[r["seq"]] for r in rows if r["seq"] in QMAP]
    with_answer = exam["mode"] in ("recite", "practice")
    return {
        "exam_id": exam_id, "mode": exam["mode"], "total": exam["total"],
        "limit_min": exam["limit_min"], "domain": "",
        "scope": exam["scope"],
        "started_at": exam["started_at"], "expires_at": exam["expires_at"],
        "questions": [(_question_with_answer(q) if with_answer else _question_public(q)) for q in picked],
    }


@router.post("/api/exam/submit")
def exam_submit(inp: ExamSubmitIn):
    """交卷：批量判分 + 落库 + 返回成绩单（含每题解析）"""
    with _db() as c:
        exam = c.execute("SELECT * FROM exams WHERE exam_id=?", (inp.exam_id,)).fetchone()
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
                                    rec_mode, inp.exam_id, submitted_at)
            else:
                # 未作答：仅计 0 分，不写入 records、不进入错题本；清理可能存在的旧同步记录
                c.execute(
                    "DELETE FROM records WHERE device_id=? AND exam_id=? AND seq=?",
                    (inp.device_id, inp.exam_id, seq))
            q = QMAP.get(seq, {})
            results.append({
                "seq": seq, "user_answer": user, "correct_answer": correct,
                "correct": bool(ok), "explain": q.get("explain", ""),
                "stem": q.get("stem", ""), "domain": q.get("domain", "D3"),
                "multi": len(correct) > 1,
                "options": [{"label": L, "text": t} for L, t in q.get("options", [])],
            })

        c.execute(
            "UPDATE exams SET correct=?,duration_sec=?,submitted_at=? WHERE exam_id=?",
            (correct_cnt, duration, submitted_at, inp.exam_id))

    total = exam["total"]
    rate = round(correct_cnt / total * 100, 1) if total else 0.0
    return {
        "exam_id": inp.exam_id, "total": total, "correct": correct_cnt,
        "rate": rate, "passed": rate >= 70.0,
        "duration_sec": duration, "submitted_at": submitted_at,
        "results": results,
    }


@router.get("/api/exams")
def exams(device_id: str, page: int = 1, size: int = 20):
    """考试历史列表（只含已交卷的，未交卷/已放弃的不出现）"""
    page = max(1, page); size = min(100, max(1, size))
    with _db() as c:
        total = c.execute("SELECT COUNT(*) FROM exams WHERE device_id=? AND submitted_at IS NOT NULL "
                          "AND mode != 'recite'", (device_id,)).fetchone()[0]
        rows = c.execute(
            "SELECT exam_id,scope,mode,total,correct,duration_sec,limit_min,started_at,submitted_at "
            "FROM exams WHERE device_id=? AND submitted_at IS NOT NULL AND mode != 'recite' "
            "ORDER BY submitted_at DESC, rowid DESC LIMIT ? OFFSET ?",
            (device_id, size, (page - 1) * size)).fetchall()
    return {"total": total, "page": page, "size": size, "items": [dict(r) for r in rows]}


@router.delete("/api/exams/{exam_id}")
def exam_delete(exam_id: str, device_id: str):
    """删除一次历史考试：连带删除它产生的答题记录（records.exam_id 关联）"""
    with _db() as c:
        row = c.execute("SELECT device_id FROM exams WHERE exam_id=?", (exam_id,)).fetchone()
        if not row:
            raise HTTPException(404, "试卷不存在")
        if row["device_id"] != device_id:
            raise HTTPException(403, "设备不匹配")
        rec_del = c.execute(
            "DELETE FROM records WHERE device_id=? AND exam_id=?", (device_id, exam_id)).rowcount
        c.execute("DELETE FROM exam_items WHERE exam_id=?", (exam_id,))
        c.execute("DELETE FROM exams WHERE exam_id=?", (exam_id,))
    return {"ok": True, "deleted_records": rec_del}


@router.post("/api/exams/clear")
def exams_clear(inp: DeviceIn):
    """清空该设备全部历史考试：连带删除对应答题记录"""
    with _db() as c:
        rec_del = c.execute(
            "DELETE FROM records WHERE device_id=? AND (exam_id IN "
            "(SELECT exam_id FROM exams WHERE device_id=?) OR (mode='exam' AND exam_id IS NULL))",
            (inp.device_id, inp.device_id)).rowcount
        c.execute(
            "DELETE FROM exam_items WHERE exam_id IN (SELECT exam_id FROM exams WHERE device_id=?)",
            (inp.device_id,))
        n = c.execute("DELETE FROM exams WHERE device_id=?", (inp.device_id,)).rowcount
    return {"ok": True, "deleted_exams": n, "deleted_records": rec_del}


@router.get("/api/exams/{exam_id}")
def exam_detail(exam_id: str, device_id: str):
    """某次考试详情：每题作答 + 对错（仅已交卷）"""
    with _db() as c:
        exam = c.execute("SELECT * FROM exams WHERE exam_id=?", (exam_id,)).fetchone()
        if not exam:
            raise HTTPException(404, "试卷不存在")
        if exam["device_id"] != device_id:
            raise HTTPException(403, "设备不匹配")
        if not exam["submitted_at"]:
            raise HTTPException(400, "该试卷尚未交卷")
        rows = c.execute(
            "SELECT seq,user_answer,correct_answer,is_correct FROM exam_items WHERE exam_id=? ORDER BY rowid",
            (exam_id,)).fetchall()
    items = []
    for r in rows:
        d = dict(r)
        q = QMAP.get(d["seq"], {})
        d["stem"] = q.get("stem", "")
        d["explain"] = q.get("explain", "")
        d["domain"] = q.get("domain", "D3")
        d["options"] = [{"label": L, "text": t} for L, t in q.get("options", [])]
        items.append(d)
    return {"exam": dict(exam), "items": items}
