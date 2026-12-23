# -*- coding: utf-8 -*-
"""请求级当前题库上下文：由中间件从 bank 参数（query 或 JSON body）注入。"""
from contextvars import ContextVar

from banks.registry import DEFAULT_BANK, get_bank

_bank_id = ContextVar("dq_bank_id", default=DEFAULT_BANK)


def set_bank_id(bank_id: str):
    return _bank_id.set(bank_id)


def reset_bank_id(token):
    _bank_id.reset(token)


def get_bank_id() -> str:
    return _bank_id.get()


def current_bank() -> dict:
    """当前请求对应的题库运行时对象（QUESTIONS / QMAP / DOMAIN_NAMES / ...）。"""
    return get_bank(get_bank_id())
