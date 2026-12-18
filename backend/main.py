# -*- coding: utf-8 -*-
"""AWS CLF-C02 刷题网站后端：FastAPI + SQLite"""
import json, os, sqlite3, uuid
from datetime import datetime
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

BASE = Path(__file__).resolve().parent
QUESTIONS = json.loads((BASE / "questions.json").read_text(encoding="utf-8"))
QMAP = {q["seq"]: q for q in QUESTIONS}
DB_PATH = os.environ.get("DB_PATH", str(BASE.parent / "data" / "quiz.db"))
Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)

def _db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def _init_db():
    with _db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id TEXT NOT NULL,
            seq INTEGER NOT NULL,
            user_answer TEXT NOT NULL,
            correct_answer TEXT NOT NULL,
            is_correct INTEGER NOT NULL,
            created_at TEXT NOT NULL
        )""")
        c.execute("CREATE INDEX IF NOT EXISTS idx_device ON records(device_id)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_device_seq ON records(device_id, seq)")
_init_db()

app = FastAPI(title="AWS CLF-C02 Quiz API", version="1.0.0")

def _norm(ans: str) -> str:
    """规范化答案：去空格/逗号，去重排序，如 'A,C' -> 'AC'"""
    return "".join(sorted(set(ch for ch in ans.upper() if ch in "ABCDE")))

class SubmitIn(BaseModel):
    device_id: str
    seq: int
    answer: str

@app.get("/api/questions")
def list_questions(page: int = 1, size: int = 20, keyword: str = "", status: str = "", device_id: str = ""):
    """题目列表：分页 / 关键词 / 答题状态筛选"""
    page = max(1, page); size = min(100, max(1, size))
    answered = {}
    if device_id:
        with _db() as c:
            for r in c.execute(
                "SELECT seq, is_correct FROM records WHERE device_id=? AND id IN "
                "(SELECT MAX(id) FROM records WHERE device_id=? GROUP BY seq)",
                (device_id, device_id)):
                answered[r["seq"]] = r["is_correct"]
    kw = keyword.strip().lower()
    result = []
    for q in QUESTIONS:
        if kw and kw not in q["stem"].lower():
            continue
        st = answered.get(q["seq"])
        if status == "correct" and st != 1: continue
        if status == "wrong" and st != 0: continue
        if status == "unanswered" and st is not None: continue
        result.append({
            "seq": q["seq"],
            "stem": q["stem"],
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
    return {
        "seq": q["seq"], "orig": q["orig"], "stem": q["stem"],
        "multi": len(q["answer"]) > 1,
        "options": [{"label": L, "text": t} for L, t in q["options"]],
        "last": last,
    }

@app.post("/api/submit")
def submit(inp: SubmitIn):
    """提交答案：判分 + 落库 + 返回对错/正确答案/解析"""
    q = QMAP.get(inp.seq)
    if not q:
        raise HTTPException(404, "题目不存在")
    user = _norm(inp.answer)
    correct = _norm(q["answer"])
    ok = 1 if user == correct else 0
    with _db() as c:
        c.execute(
            "INSERT INTO records(device_id,seq,user_answer,correct_answer,is_correct,created_at) "
            "VALUES(?,?,?,?,?,?)",
            (inp.device_id, inp.seq, user, correct, ok,
             datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    return {"correct": bool(ok), "user_answer": user, "correct_answer": correct,
            "explain": q["explain"]}

@app.get("/api/records")
def records(device_id: str, page: int = 1, size: int = 20):
    """答题记录：按时间倒序"""
    page = max(1, page); size = min(100, max(1, size))
    with _db() as c:
        total = c.execute("SELECT COUNT(*) FROM records WHERE device_id=?", (device_id,)).fetchone()[0]
        rows = c.execute(
            "SELECT seq,user_answer,correct_answer,is_correct,created_at FROM records "
            "WHERE device_id=? ORDER BY id DESC LIMIT ? OFFSET ?",
            (device_id, size, (page - 1) * size)).fetchall()
    return {"total": total, "page": page, "size": size,
            "items": [dict(r) for r in rows]}

@app.get("/api/stats")
def stats(device_id: str):
    """学习统计：总作答/答对/正确率/已练题目数"""
    with _db() as c:
        total = c.execute("SELECT COUNT(*) FROM records WHERE device_id=?", (device_id,)).fetchone()[0]
        correct = c.execute("SELECT COUNT(*) FROM records WHERE device_id=? AND is_correct=1", (device_id,)).fetchone()[0]
        unique = c.execute("SELECT COUNT(DISTINCT seq) FROM records WHERE device_id=?", (device_id,)).fetchone()[0]
    return {"total": total, "correct": correct, "unique": unique,
            "rate": round(correct / total * 100, 1) if total else 0.0}

@app.get("/health")
def health():
    return {"status": "ok", "questions": len(QUESTIONS)}

@app.get("/api/meta")
def meta():
    return {"total": len(QUESTIONS),
            "single": sum(1 for q in QUESTIONS if len(q["answer"]) == 1),
            "multi": sum(1 for q in QUESTIONS if len(q["answer"]) > 1)}

# 静态前端（Vue 构建产物）；放在最后，作为 SPA fallback
STATIC = BASE / "static"
if (STATIC / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(STATIC / "assets")), name="assets")

@app.get("/{full_path:path}")
def spa(full_path: str):
    if full_path.startswith("api/") or full_path == "health":
        raise HTTPException(404, "not found")
    candidate = STATIC / full_path
    if full_path and candidate.is_file():
        return FileResponse(str(candidate))
    index = STATIC / "index.html"
    if index.exists():
        return FileResponse(str(index))
    return JSONResponse({"msg": "前端未构建"}, status_code=503)
