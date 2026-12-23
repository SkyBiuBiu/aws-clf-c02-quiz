# -*- coding: utf-8 -*-
"""数据访问层：SQLite 连接池、建表/迁移、通用查询辅助。

多题库隔离：records / exams / mastered 均带 bank_id，所有查询与写入按 bank_id 过滤；
旧库自动迁移，已有数据归入默认题库 clf-c02，零丢失。
"""
import os
import queue
import sqlite3
from datetime import datetime
from pathlib import Path

from banks.registry import DEFAULT_BANK, get_bank

DB_PATH = os.environ.get("DB_PATH", str(Path(__file__).resolve().parent.parent / "data" / "quiz.db"))
Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)

# SQLite 连接池：连接跨线程复用（check_same_thread=False），避免每请求新建连接的开销。
# 用带队列上限的池；归还时若池满则关闭，防止连接无限增长。
_DB_POOL = queue.Queue(maxsize=8)


class _PooledConnection:
    """把 sqlite3 连接包装成上下文管理器：退出时提交/回滚并归还连接池。"""

    def __init__(self, pool, conn):
        self._pool = pool
        self._conn = conn

    def __enter__(self):
        return self._conn.__enter__()

    def __exit__(self, exc_type, exc, tb):
        try:
            return self._conn.__exit__(exc_type, exc, tb)
        finally:
            try:
                self._pool.put_nowait(self._conn)
            except queue.Full:
                self._conn.close()


def _db():
    try:
        conn = _DB_POOL.get_nowait()
    except queue.Empty:
        conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        conn.row_factory = sqlite3.Row
    return _PooledConnection(_DB_POOL, conn)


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
        # 迁移：旧库 records 可能没有 mode / exam_id / bank_id 列
        rcols = [r["name"] for r in c.execute("PRAGMA table_info(records)")]
        if "mode" not in rcols:
            c.execute("ALTER TABLE records ADD COLUMN mode TEXT NOT NULL DEFAULT 'practice'")
        if "exam_id" not in rcols:
            c.execute("ALTER TABLE records ADD COLUMN exam_id TEXT")
        if "bank_id" not in rcols:
            c.execute(f"ALTER TABLE records ADD COLUMN bank_id TEXT NOT NULL DEFAULT '{DEFAULT_BANK}'")
        c.execute("CREATE INDEX IF NOT EXISTS idx_records_exam ON records(exam_id)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_records_bank_device ON records(bank_id, device_id, seq)")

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
        # 迁移：旧库 exams 可能没有 expires_at / bank_id 列
        ecols = [r["name"] for r in c.execute("PRAGMA table_info(exams)")]
        if "expires_at" not in ecols:
            c.execute("ALTER TABLE exams ADD COLUMN expires_at INTEGER")
        if "bank_id" not in ecols:
            c.execute(f"ALTER TABLE exams ADD COLUMN bank_id TEXT NOT NULL DEFAULT '{DEFAULT_BANK}'")
        c.execute("CREATE INDEX IF NOT EXISTS idx_exams_bank_device ON exams(bank_id, device_id)")

        c.execute("""CREATE TABLE IF NOT EXISTS exam_items (
            exam_id TEXT NOT NULL,
            seq INTEGER NOT NULL,
            user_answer TEXT,
            correct_answer TEXT NOT NULL,
            is_correct INTEGER,
            viewed_explain INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (exam_id, seq)
        )""")
        # 迁移：旧库 exam_items 可能没有 viewed_explain 列（练习模式「查看解析」单独标记，不计错题）
        icols = [r["name"] for r in c.execute("PRAGMA table_info(exam_items)")]
        if "viewed_explain" not in icols:
            c.execute("ALTER TABLE exam_items ADD COLUMN viewed_explain INTEGER NOT NULL DEFAULT 0")

        c.execute("""CREATE TABLE IF NOT EXISTS mastered (
            device_id TEXT NOT NULL,
            seq INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            PRIMARY KEY (device_id, seq)
        )""")
        # 迁移：mastered 主键需要纳入 bank_id，SQLite 不支持直接改主键，重建并回填旧数据
        mcols = [r["name"] for r in c.execute("PRAGMA table_info(mastered)")]
        if "bank_id" not in mcols:
            c.execute("""CREATE TABLE mastered_new (
                device_id TEXT NOT NULL,
                bank_id TEXT NOT NULL DEFAULT '""" + DEFAULT_BANK + """',
                seq INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY (device_id, bank_id, seq)
            )""")
            c.execute("INSERT INTO mastered_new(device_id, bank_id, seq, created_at) "
                      f"SELECT device_id, '{DEFAULT_BANK}', seq, created_at FROM mastered")
            c.execute("DROP TABLE mastered")
            c.execute("ALTER TABLE mastered_new RENAME TO mastered")
        c.execute("CREATE INDEX IF NOT EXISTS idx_mastered_bank_device ON mastered(bank_id, device_id)")


def _save_answer_record(c, device_id: str, seq: int, user_answer: str, correct_answer: str,
                        is_correct: int, mode: str, exam_id, created_at: str,
                        bank_id: str = DEFAULT_BANK):
    """写入/更新一次作答记录（幂等），并维护错题本状态：
    - 同一试卷同一题重复同步（离线重试、练习逐题落库后交卷对账）只更新原记录，不重复插入；
    - 答错时清除该题在当前题库的「已掌握」标记：已掌握/清空后再答错，能重新回到错题本；
    - 未作答不写入 records（调用方只在有作答时调用）。"""
    row = None
    if exam_id:
        row = c.execute(
            "SELECT id FROM records WHERE bank_id=? AND device_id=? AND exam_id=? AND seq=? "
            "ORDER BY id DESC LIMIT 1",
            (bank_id, device_id, exam_id, seq)).fetchone()
    if row:
        c.execute(
            "UPDATE records SET user_answer=?, correct_answer=?, is_correct=?, mode=? WHERE id=?",
            (user_answer, correct_answer, is_correct, mode, row["id"]))
    else:
        c.execute(
            "INSERT INTO records(bank_id,device_id,seq,user_answer,correct_answer,is_correct,mode,exam_id,created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            (bank_id, device_id, seq, user_answer, correct_answer, is_correct, mode, exam_id, created_at))
    if is_correct == 0:
        c.execute("DELETE FROM mastered WHERE bank_id=? AND device_id=? AND seq=?",
                  (bank_id, device_id, seq))


def _last_map(c, device_id: str, bank_id: str = DEFAULT_BANK) -> dict:
    """当前题库每道题的最近一次作答结果：{seq: is_correct}"""
    return {r["seq"]: r["is_correct"] for r in c.execute(
        "SELECT seq, is_correct FROM records WHERE bank_id=? AND device_id=? AND id IN "
        "(SELECT MAX(id) FROM records WHERE bank_id=? AND device_id=? GROUP BY seq)",
        (bank_id, device_id, bank_id, device_id))}


def _mastered_set(c, device_id: str, bank_id: str = DEFAULT_BANK) -> set:
    return {r["seq"] for r in c.execute(
        "SELECT seq FROM mastered WHERE bank_id=? AND device_id=?", (bank_id, device_id))}


def _wrong_rows(c, device_id: str, bank_id: str = DEFAULT_BANK, domain: str = ""):
    """当前题库的错题集合：最近一次作答为错误、且未标记已掌握。"""
    rows = c.execute(
        "SELECT r.seq, r.user_answer, r.correct_answer, r.created_at, "
        "(SELECT COUNT(*) FROM records x WHERE x.bank_id=r.bank_id AND x.device_id=r.device_id "
        "AND x.seq=r.seq AND x.is_correct=0) AS wrong_cnt "
        "FROM records r WHERE r.bank_id=? AND r.device_id=? AND r.is_correct=0 AND r.id IN "
        "(SELECT MAX(id) FROM records WHERE bank_id=? AND device_id=? GROUP BY seq) "
        "AND NOT EXISTS (SELECT 1 FROM mastered m WHERE m.bank_id=r.bank_id "
        "AND m.device_id=r.device_id AND m.seq=r.seq) "
        "ORDER BY wrong_cnt DESC, r.id DESC",
        (bank_id, device_id, bank_id, device_id)).fetchall()
    if domain:
        qmap = get_bank(bank_id)["qmap"]
        rows = [r for r in rows if qmap.get(r["seq"], {}).get("domain") == domain]
    return rows


_init_db()
