# -*- coding: utf-8 -*-
"""数据访问层：SQLite 连接池、建表/迁移、通用查询辅助。"""
import os
import queue
import sqlite3
from datetime import datetime
from pathlib import Path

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


def _last_map(c, device_id: str) -> dict:
    """每道题的最近一次作答结果：{seq: is_correct}"""
    return {r["seq"]: r["is_correct"] for r in c.execute(
        "SELECT seq, is_correct FROM records WHERE device_id=? AND id IN "
        "(SELECT MAX(id) FROM records WHERE device_id=? GROUP BY seq)",
        (device_id, device_id))}


_init_db()
