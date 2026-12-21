# -*- coding: utf-8 -*-
"""AWS CLF-C02 刷题网站后端：FastAPI 应用装配入口。"""
import json
from urllib.parse import parse_qs

from fastapi import FastAPI
from starlette.responses import JSONResponse

from db import _db  # noqa: F401  测试与内部复用
from routers import questions, exams, wrong, records, meta, device
from security import verify_device

app = FastAPI(title="AWS CLF-C02 Quiz API", version="2.1.0")

# 无需设备凭证的公开接口（静态元数据 / 健康检查 / 凭证签发）
_PUBLIC_PATHS = {"/health", "/api/meta", "/api/domains", "/api/device/claim"}


class DeviceGuardMiddleware:
    """匿名设备凭证守卫：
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
        if not path.startswith("/api/") or path in _PUBLIC_PATHS:
            await self.app(scope, receive, send)
            return

        token = None
        headers = {}
        for k, v in scope.get("headers", []):
            headers[k] = v
            if k == b"cookie":
                for part in v.decode("latin-1").split(";"):
                    name, _, val = part.strip().partition("=")
                    if name == "dq_device":
                        token = val
        bound = verify_device(token) if token else None
        if not bound:
            resp = JSONResponse({"detail": "缺少或无效的设备凭证，请先调用 /api/device/claim"}, status_code=401)
            await resp(scope, receive, send)
            return

        qs = parse_qs(scope.get("query_string", b"").decode("latin-1"))
        if any(d and d != bound for d in qs.get("device_id", [])):
            resp = JSONResponse({"detail": "设备凭证与请求设备不一致"}, status_code=403)
            await resp(scope, receive, send)
            return

        ctype = headers.get(b"content-type", b"").decode("latin-1")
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
            if body:
                try:
                    data = json.loads(body)
                    if isinstance(data, dict):
                        bd = data.get("device_id")
                        if bd and bd != bound:
                            resp = JSONResponse({"detail": "设备凭证与请求设备不一致"}, status_code=403)
                            await resp(scope, receive, send)
                            return
                except ValueError:
                    pass
            sent = False

            async def replay():
                nonlocal sent
                if not sent:
                    sent = True
                    return {"type": "http.request", "body": body, "more_body": False}
                return await receive()

            await self.app(scope, replay, send)
            return

        await self.app(scope, receive, send)


app.add_middleware(DeviceGuardMiddleware)

app.include_router(questions.router)
app.include_router(exams.router)
app.include_router(wrong.router)
app.include_router(records.router)
app.include_router(meta.router)
app.include_router(device.router)
