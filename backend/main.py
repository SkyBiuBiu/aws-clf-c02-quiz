# -*- coding: utf-8 -*-
"""AWS CLF-C02 刷题网站后端：FastAPI + SQLite（纯 API，静态页交给 nginx）"""
import json, os, sqlite3, time, uuid, random
from datetime import datetime
from pathlib import Path
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

BASE = Path(__file__).resolve().parent
QUESTIONS = json.loads((BASE / "questions.json").read_text(encoding="utf-8"))
QMAP = {q["seq"]: q for q in QUESTIONS}
DB_PATH = os.environ.get("DB_PATH", str(BASE.parent / "data" / "quiz.db"))
Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)

DOMAIN_NAMES = {
    "D1": "云概念 Cloud Concepts",
    "D2": "安全与合规 Security & Compliance",
    "D3": "云技术与服务 Cloud Technology & Services",
    "D4": "计费、定价与支持 Billing, Pricing & Support",
}


def _db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _init_db():
    with _db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id TEXT NOT NULL,
            seq INTEGER NOT NULL,
            user_answer TEXT NOT NULL,
            correct_answer TEXT NOT NULL,
            is_correct INTEGER NOT NULL,
            mode TEXT NOT NULL DEFAULT 'practice',
            exam_id TEXT,
            created_at TEXT NOT NULL
        )""")
        c.execute("CREATE INDEX IF NOT EXISTS idx_device ON records(device_id)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_device_seq ON records(device_id, seq)")
        # 迁移：旧库 records 可能没有 mode / exam_id 列
        rcols = [r["name"] for r in c.execute("PRAGMA table_info(records)")]
        if "mode" not in rcols:
            c.execute("ALTER TABLE records ADD COLUMN mode TEXT NOT NULL DEFAULT 'practice'")
        if "exam_id" not in rcols:
            c.execute("ALTER TABLE records ADD COLUMN exam_id TEXT")
        c.execute("CREATE INDEX IF NOT EXISTS idx_records_exam ON records(exam_id)")

        c.execute("""CREATE TABLE IF NOT EXISTS exams (
            exam_id TEXT PRIMARY KEY,
            device_id TEXT NOT NULL,
            scope TEXT NOT NULL,
            mode TEXT NOT NULL,
            total INTEGER NOT NULL,
            correct INTEGER,
            duration_sec INTEGER NOT NULL,
            limit_min INTEGER,
            started_at TEXT NOT NULL,
            submitted_at TEXT,
            expires_at INTEGER
        )""")
        c.execute("CREATE INDEX IF NOT EXISTS idx_exam_device ON exams(device_id)")
        # 迁移：旧库 exams 可能没有 expires_at 列
        ecols = [r["name"] for r in c.execute("PRAGMA table_info(exams)")]
        if "expires_at" not in ecols:
            c.execute("ALTER TABLE exams ADD COLUMN expires_at INTEGER")

        c.execute("""CREATE TABLE IF NOT EXISTS exam_items (
            exam_id TEXT NOT NULL,
            seq INTEGER NOT NULL,
            user_answer TEXT,
            correct_answer TEXT NOT NULL,
            is_correct INTEGER,
            PRIMARY KEY (exam_id, seq)
        )""")

        c.execute("""CREATE TABLE IF NOT EXISTS mastered (
            device_id TEXT NOT NULL,
            seq INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            PRIMARY KEY (device_id, seq)
        )""")

_init_db()

app = FastAPI(title="AWS CLF-C02 Quiz API", version="2.1.0")


def _norm(ans: str) -> str:
    """规范化答案：去空格/逗号，去重排序，如 'A,C' -> 'AC'"""
    return "".join(sorted(set(ch for ch in ans.upper() if ch in "ABCDE")))


def _last_map(c, device_id: str) -> dict:
    """每道题的最近一次作答结果：{seq: is_correct}"""
    return {r["seq"]: r["is_correct"] for r in c.execute(
        "SELECT seq, is_correct FROM records WHERE device_id=? AND id IN "
        "(SELECT MAX(id) FROM records WHERE device_id=? GROUP BY seq)",
        (device_id, device_id))}


def _question_public(q: dict) -> dict:
    return {
        "seq": q["seq"], "orig": q.get("orig", q["seq"]), "stem": q["stem"],
        "domain": q.get("domain", "D3"),
        "multi": len(q["answer"]) > 1,
        "options": [{"label": L, "text": t} for L, t in q["options"]],
    }


def _question_with_answer(q: dict) -> dict:
    """背题模式专用：直接附带正确选项字母与解析（exam/practice 不返回，避免泄题）"""
    out = _question_public(q)
    out["correct_answer"] = _norm(q["answer"])
    out["explain"] = q.get("explain", "")
    return out


class SubmitIn(BaseModel):
    device_id: str
    seq: int
    answer: str
    mode: str = "practice"


class ExamCreateIn(BaseModel):
    device_id: str
    count: int = 0            # 0 = 全量
    domain: str = ""          # 空 = 全部考域
    mode: str = "exam"        # exam=交卷后出分 / practice=每题即反馈 / recite=背题直接看答案解析
    limit_min: float = 0     # 0 = 不限时（容错小数，服务端取整）
    seqs: list = []           # 指定题号列表（错题重练），非空时忽略 count/domain/order/only
    scope: str = ""           # 组卷来源标记，如 '错题重练'
    order: str = "random"     # random=乱序 / seq=按题号顺序
    only: str = "all"         # all=全部 / unanswered=仅未做过 / wrong=仅做错过（未掌握）


class ExamSubmitIn(BaseModel):
    exam_id: str
    device_id: str
    answers: list             # [{"seq":1,"answer":"C"}, ...]


class DeviceIn(BaseModel):
    device_id: str


class RecordIdsIn(BaseModel):
    device_id: str
    ids: list = []


class WrongClearIn(BaseModel):
    device_id: str
    domain: str = ""          # 空 = 全部考域；指定考域只清该考域错题


class WrongRestoreIn(BaseModel):
    device_id: str
    seqs: list = []


class RecordsClearIn(BaseModel):
    device_id: str
    scope: str = "all"        # all / exam / practice


@app.get("/api/questions")
def list_questions(page: int = 1, size: int = 20, keyword: str = "",
                   status: str = "", domain: str = "", device_id: str = ""):
    """题目列表：分页 / 关键词 / 答题状态 / 考域筛选"""
    page = max(1, page); size = min(200, max(1, size))
    answered = {}
    if device_id:
        with _db() as c:
            answered = _last_map(c, device_id)
    kw = keyword.strip().lower()
    result = []
    for q in QUESTIONS:
        if kw and kw not in q["stem"].lower():
            continue
        if domain and q.get("domain") != domain:
            continue
        st = answered.get(q["seq"])
        if status == "correct" and st != 1: continue
        if status == "wrong" and st != 0: continue
        if status == "unanswered" and st is not None: continue
        result.append({
            "seq": q["seq"], "stem": q["stem"], "domain": q.get("domain", "D3"),
            "multi": len(q["answer"]) > 1,
            "option_count": len(q["options"]),
            "status": "correct" if st == 1 else ("wrong" if st == 0 else "unanswered"),
        })
    total = len(result)
    start = (page - 1) * size
    return {"total": total, "page": page, "size": size,
            "items": result[start:start + size]}


@app.get("/api/questions/{seq}")
def get_question(seq: int, device_id: str = ""):
    """题目详情：题干 + 选项（不含答案），附该设备最近一次作答"""
    q = QMAP.get(seq)
    if not q:
        raise HTTPException(404, "题目不存在")
    last = None
    if device_id:
        with _db() as c:
            r = c.execute(
                "SELECT user_answer, is_correct FROM records WHERE device_id=? AND seq=? "
                "ORDER BY id DESC LIMIT 1", (device_id, seq)).fetchone()
            if r:
                last = {"user_answer": r["user_answer"], "is_correct": bool(r["is_correct"])}
    out = _question_public(q)
    out["last"] = last
    return out


@app.post("/api/submit")
def submit(inp: SubmitIn):
    """单题提交：判分 + 落库 + 返回对错/正确答案/解析"""
    q = QMAP.get(inp.seq)
    if not q:
        raise HTTPException(404, "题目不存在")
    user = _norm(inp.answer)
    correct = _norm(q["answer"])
    ok = 1 if user == correct else 0
    with _db() as c:
        c.execute(
            "INSERT INTO records(device_id,seq,user_answer,correct_answer,is_correct,mode,created_at) "
            "VALUES(?,?,?,?,?,?,?)",
            (inp.device_id, inp.seq, user, correct, ok, inp.mode, _now()))
    return {"correct": bool(ok), "user_answer": user, "correct_answer": correct,
            "explain": q["explain"]}


@app.post("/api/check")
def check(inp: SubmitIn):
    """即时判分：只返回对错，不落库（交卷时统一落库）"""
    q = QMAP.get(inp.seq)
    if not q:
        raise HTTPException(404, "题目不存在")
    user = _norm(inp.answer)
    correct = _norm(q["answer"])
    return {"correct": bool(user) and user == correct, "user_answer": user,
            "correct_answer": correct, "explain": q["explain"],
            "empty": not user}


@app.post("/api/exam/create")
def exam_create(inp: ExamCreateIn):
    """创建试卷：范围/考域/顺序/只刷未做/只刷错题，返回题目（不含答案），落 exams/exam_items"""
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
        "questions": [(_question_with_answer(q) if is_recite else _question_public(q)) for q in picked],
    }


@app.get("/api/exam/{exam_id}/paper")
def exam_paper(exam_id: str, device_id: str):
    """取回未交卷试卷（刷新/关闭页面后恢复答题用）：结构同 create，不含答案"""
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
    is_recite = exam["mode"] == "recite"
    return {
        "exam_id": exam_id, "mode": exam["mode"], "total": exam["total"],
        "limit_min": exam["limit_min"], "domain": "",
        "scope": exam["scope"],
        "started_at": exam["started_at"], "expires_at": exam["expires_at"],
        "questions": [(_question_with_answer(q) if is_recite else _question_public(q)) for q in picked],
    }


@app.post("/api/exam/submit")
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
            # 每道题作答也进 records（带 exam_id，删考试时可连带清理），错题本/统计统一
            c.execute(
                "INSERT INTO records(device_id,seq,user_answer,correct_answer,is_correct,mode,exam_id,created_at) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (inp.device_id, seq, user, correct, ok, rec_mode, inp.exam_id, submitted_at))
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


@app.get("/api/exams")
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


@app.delete("/api/exams/{exam_id}")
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


@app.post("/api/exams/clear")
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


@app.get("/api/exams/{exam_id}")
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


@app.get("/api/wrong")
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


@app.post("/api/wrong/clear")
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


@app.post("/api/wrong/restore")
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


@app.post("/api/wrong/master")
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


@app.post("/api/wrong/unmaster")
def wrong_unmaster(inp: dict):
    """取消掌握标记：重新纳入错题本"""
    device_id = inp.get("device_id", "")
    seq = inp.get("seq")
    with _db() as c:
        c.execute("DELETE FROM mastered WHERE device_id=? AND seq=?", (device_id, seq))
    return {"ok": True}


@app.get("/api/records")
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


@app.post("/api/records/delete")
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


@app.post("/api/records/clear")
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


@app.get("/api/stats")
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


@app.get("/api/domains")
def domains():
    """四大考域 + 各域题数"""
    dist = {}
    for q in QUESTIONS:
        d = q.get("domain", "D3")
        dist[d] = dist.get(d, 0) + 1
    return [{"code": d, "name": DOMAIN_NAMES[d], "count": dist.get(d, 0)}
            for d in ["D1", "D2", "D3", "D4"]]


@app.get("/api/meta")
def meta():
    dist = {}
    for q in QUESTIONS:
        d = q.get("domain", "D3")
        dist[d] = dist.get(d, 0) + 1
    return {"total": len(QUESTIONS),
            "single": sum(1 for q in QUESTIONS if len(q["answer"]) == 1),
            "multi": sum(1 for q in QUESTIONS if len(q["answer"]) > 1),
            "domains": dist}


@app.get("/health")
def health():
    return {"status": "ok", "questions": len(QUESTIONS)}
