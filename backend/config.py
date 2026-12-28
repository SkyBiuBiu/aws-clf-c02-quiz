# -*- coding: utf-8 -*-
"""配置与题库序列化：常量、答案规范化、题目对外序列化。

题库本体由 banks/registry.py 按 bank_id 注册与懒加载，
当前请求使用哪个题库由 bank_ctx.current_bank() 决定（默认 clf-c02）。
"""
from bank_ctx import current_bank
from banks.registry import DEFAULT_BANK, get_bank

APP_VERSION = "v2.3.0"

# 试卷分片下发大小：首屏只返回 1 个分片，其余按需/后台空闲预取，避免整卷阻塞首屏
EXAM_CHUNK_SIZE = 20

# 兼容旧引用（默认题库）；路由层应改用 current_bank()
QUESTIONS = get_bank(DEFAULT_BANK)["questions"]
QMAP = get_bank(DEFAULT_BANK)["qmap"]
DOMAIN_NAMES = get_bank(DEFAULT_BANK)["domain_names"]


def _norm(ans: str) -> str:
    """规范化答案：去空格/逗号，去重排序，如 'A,C' -> 'AC'；支持 A–F 六选项。"""
    return "".join(sorted(set(ch for ch in (ans or "").upper() if ch in "ABCDEF")))


def _question_public(q: dict) -> dict:
    out = {
        "seq": q["seq"], "orig": q.get("orig", q["seq"]), "stem": q["stem"],
        "domain": q.get("domain") or current_bank()["default_domain"],
        "multi": len(q["answer"]) > 1,
        "options": [{"label": L, "text": t} for L, t in q["options"]],
    }
    if q.get("images"):
        out["images"] = q["images"]
    return out


def _question_with_answer(q: dict) -> dict:
    """附带正确选项字母与解析：背题模式 / 练习模式使用。
    练习模式需在作答后即时反馈，随卷下发以便前端本地判分（免去一次网络往返）；
    考试模式（exam）始终用 _question_public，交卷前绝不返回答案。"""
    out = _question_public(q)
    out["correct_answer"] = _norm(q["answer"])
    out["explain"] = q.get("explain", "")
    return out
