# -*- coding: utf-8 -*-
"""pytest 全局夹具：在导入 main 前把 DB_PATH 指向临时库，绝不污染生产数据。"""
import os
import sys
import tempfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

# 每个测试会话一个临时目录；用环境变量让 main.py 的 DB_PATH 在导入时即绑定到临时库
_TMP = tempfile.mkdtemp(prefix="aws-quiz-test-")
os.environ["DB_PATH"] = str(Path(_TMP) / "quiz.db")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(main.app) as c:
        # 认领默认测试设备凭证（HttpOnly Cookie 由 TestClient 自动保存）
        r = c.post("/api/device/claim", json={"device_id": "test-device-001"})
        assert r.status_code == 200
        yield c


@pytest.fixture(autouse=True)
def clean_db():
    """每条用例前清空所有业务表，保证用例相互独立。"""
    with main._db() as c:
        c.execute("DELETE FROM records")
        c.execute("DELETE FROM exam_items")
        c.execute("DELETE FROM exams")
        c.execute("DELETE FROM mastered")
    yield


@pytest.fixture
def device():
    return "test-device-001"
