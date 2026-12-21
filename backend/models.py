# -*- coding: utf-8 -*-
"""请求模型：所有 Pydantic 输入 schema。"""
from pydantic import BaseModel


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


class ExamAnswerIn(BaseModel):
    exam_id: str
    device_id: str
    seq: int
    answer: str = ""
    viewed_explain: bool = False   # 练习模式仅查看解析（未作答）：只标记，不计错题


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
