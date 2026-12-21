# -*- coding: utf-8 -*-
"""AWS CLF-C02 刷题网站后端：FastAPI 应用装配入口。"""
from fastapi import FastAPI

from db import _db  # noqa: F401  测试与内部复用
from routers import questions, exams, wrong, records, meta

app = FastAPI(title="AWS CLF-C02 Quiz API", version="2.1.0")

app.include_router(questions.router)
app.include_router(exams.router)
app.include_router(wrong.router)
app.include_router(records.router)
app.include_router(meta.router)
