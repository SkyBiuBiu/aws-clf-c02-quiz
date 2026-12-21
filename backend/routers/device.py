# -*- coding: utf-8 -*-
"""路由：匿名设备凭证签发（claim）。

- 请求可带已有的 device_id（localStorage 老值）→ 服务端原样认领并签名，保证老数据不丢。
- 不带或格式非法 → 服务端生成新的随机 device_id。
- 签发结果写入 HttpOnly + SameSite=Lax Cookie，前端后续请求自动携带。
"""
import uuid

from fastapi import APIRouter, Response
from pydantic import BaseModel

from security import sign_device, valid_device_id

router = APIRouter()

COOKIE_NAME = "dq_device"
COOKIE_MAX_AGE = 2 * 365 * 24 * 3600  # 2 年


class DeviceClaimIn(BaseModel):
    device_id: str = ""


@router.post("/api/device/claim")
def device_claim(inp: DeviceClaimIn, response: Response):
    did = (inp.device_id or "").strip()
    if not valid_device_id(did):
        did = uuid.uuid4().hex
    response.set_cookie(
        COOKIE_NAME, sign_device(did),
        max_age=COOKIE_MAX_AGE, path="/",
        httponly=True, samesite="lax",
    )
    return {"ok": True, "device_id": did}
