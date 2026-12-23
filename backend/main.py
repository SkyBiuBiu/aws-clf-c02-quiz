# -*- coding: utf-8 -*-
"""AWS 认证刷题网站后端：FastAPI 应用装配入口（支持多题库）。"""
import json
from urllib.parse import parse_qs

from fastapi import FastAPI
from starlette.responses import JSONResponse

from bank_ctx import reset_bank_id, set_bank_id
from banks.registry import BANK_IDS, DEFAULT_BANK
from db import _db  # noqa: F401  测试与内部复用
from routers import questions, exams, wrong, records, meta, device
from security import verify_device

app = FastAPI(title="AWS Certification Quiz API", version="2.1.0")

# 无需设备凭证的公开接口（题库清单 / 静态元数据 / 健康检查 / 凭证签发）
_PUBLIC_PATHS = {"/health", "/api/banks", "/api/meta", "/api/domains", "/api/device/claim"}


class DeviceGuardMiddleware:
    """题库上下文 + 匿名设备凭证守卫：
    - 从 query 或 JSON body 解析 bank，设置请求级 ContextVar（默认 clf-c02）；
    - 校验 dq_device Cookie 的 HMAC 签名，未绑定/伪造返回 401；
    - 查询参数与 JSON 请求体中的 device_id 必须与凭证绑定的一致，否则 403，防止越权读写他人数据；
    - 对于 JSON 请求体，读取后需原样回放给下游（ASGI receive 重放）。
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        qs = parse_qs(scope.get("query_string", b"").decode("latin-1"))
        headers = {}
        for k, v in scope.get("headers", []):
            headers[k] = v

        ctype = headers.get(b"content-type", b"").decode("latin-1")
        body = b""
        replay = receive
        if "application/json" in ctype and scope.get("method") in ("POST", "PUT", "PATCH", "DELETE"):
            chunks = []
            while True:
                msg = await receive()
                if msg["type"] != "http.request":
                    break
                chunks.append(msg.get("body", b""))
                if not msg.get("more_body"):
                    break
            body = b"".join(chunks)
            sent = False

            async def replay_body():
                nonlocal sent
                if not sent:
                    sent = True
                    return {"type": "http.request", "body": body, "more_body": False}
                return await receive()

            replay = replay_body

        data = None
        if body:
            try:
                parsed = json.loads(body)
                if isinstance(parsed, dict):
                    data = parsed
            except ValueError:
                pass

        # 题库参数：query 优先，其次 JSON body；非法值直接拒绝，避免静默回退到错误题库
        bank_id = (qs.get("bank") or [""])[0] or (data or {}).get("bank") or DEFAULT_BANK
        if bank_id not in BANK_IDS:
            resp = JSONResponse({"detail": f"未知题库: {bank_id}"}, status_code=400)
            await resp(scope, receive, send)
            return
        token = set_bank_id(bank_id)
        try:
            if not path.startswith("/api/") or path in _PUBLIC_PATHS:
                await self.app(scope, replay, send)
                return

            token_cookie = None
            for k, v in scope.get("headers", []):
                if k == b"cookie":
                    for part in v.decode("latin-1").split(";"):
                        name, _, val = part.strip().partition("=")
                        if name == "dq_device":
                            token_cookie = val
            bound = verify_device(token_cookie) if token_cookie else None
            if not bound:
                resp = JSONResponse({"detail": "缺少或无效的设备凭证，请先调用 /api/device/claim"}, status_code=401)
                await resp(scope, receive, send)
                return

            if any(d and d != bound for d in qs.get("device_id", [])):
                resp = JSONResponse({"detail": "设备凭证与请求设备不一致"}, status_code=403)
                await resp(scope, receive, send)
                return
            if data and data.get("device_id") and data["device_id"] != bound:
                resp = JSONResponse({"detail": "设备凭证与请求设备不一致"}, status_code=403)
                await resp(scope, receive, send)
                return

            await self.app(scope, replay, send)
        finally:
            reset_bank_id(token)


app.add_middleware(DeviceGuardMiddleware)

app.include_router(questions.router)
app.include_router(exams.router)
app.include_router(wrong.router)
app.include_router(records.router)
app.include_router(meta.router)
app.include_router(device.router)
