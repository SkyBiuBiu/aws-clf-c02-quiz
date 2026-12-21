# -*- coding: utf-8 -*-
"""配置与题库：常量、题库加载、题目对外序列化。"""
import json
from pathlib import Path

APP_VERSION = "v2.1.0"

# 试卷分片下发大小：首屏只返回 1 个分片，其余按需/后台空闲预取，避免 719 题整卷阻塞首屏
EXAM_CHUNK_SIZE = 20

BASE = Path(__file__).resolve().parent
QUESTIONS = json.loads((BASE / "questions.json").read_text(encoding="utf-8"))
QMAP = {q["seq"]: q for q in QUESTIONS}

DOMAIN_NAMES = {
    "D1": "云概念 Cloud Concepts",
    "D2": "安全与合规 Security & Compliance",
    "D3": "云技术与服务 Cloud Technology & Services",
    "D4": "计费、定价与支持 Billing, Pricing & Support",
}


def _norm(ans: str) -> str:
    """规范化答案：去空格/逗号，去重排序，如 'A,C' -> 'AC'"""
    return "".join(sorted(set(ch for ch in ans.upper() if ch in "ABCDE")))


def _question_public(q: dict) -> dict:
    return {
        "seq": q["seq"], "orig": q.get("orig", q["seq"]), "stem": q["stem"],
        "domain": q.get("domain", "D3"),
        "multi": len(q["answer"]) > 1,
        "options": [{"label": L, "text": t} for L, t in q["options"]],
    }


def _question_with_answer(q: dict) -> dict:
    """附带正确选项字母与解析：背题模式 / 练习模式使用。
    练习模式需在作答后即时反馈，随卷下发以便前端本地判分（免去一次网络往返）；
    考试模式（exam）始终用 _question_public，交卷前绝不返回答案。"""
    out = _question_public(q)
    out["correct_answer"] = _norm(q["answer"])
    out["explain"] = q.get("explain", "")
    return out
