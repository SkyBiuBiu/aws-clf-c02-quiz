# -*- coding: utf-8 -*-
"""匿名设备凭证：服务端 HMAC 签名的 device token（HttpOnly Cookie 承载）。

- 密钥优先取环境变量 DEVICE_SECRET；否则自动生成并持久化在数据目录 .device_secret（0600）。
- 老用户迁移：首次 claim 传入 localStorage 里已有的 device_id 即完成认领，历史数据不丢。
"""
import hashlib
import hmac
import os
import re
import secrets
from pathlib import Path

from db import DB_PATH

_DEVICE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,80}$")


def _load_secret() -> bytes:
    env = os.environ.get("DEVICE_SECRET")
    if env:
        return env.encode("utf-8")
    p = Path(DB_PATH).parent / ".device_secret"
    try:
        if p.exists():
            val = p.read_text(encoding="utf-8").strip()
            if val:
                return val.encode("utf-8")
        val = secrets.token_hex(32)
        p.write_text(val, encoding="utf-8")
        try:
            os.chmod(p, 0o600)
        except OSError:
            pass
        return val.encode("utf-8")
    except OSError:
        # 只读文件系统兜底：进程内固定密钥（重启后旧 cookie 失效，前端会自动重新 claim）
        return b"aws-clf-c02-device-fallback-secret"


_SECRET = _load_secret()


def valid_device_id(device_id: str) -> bool:
    return bool(device_id) and bool(_DEVICE_ID_RE.match(device_id))


def sign_device(device_id: str) -> str:
    """生成 <device_id>.<hmac> 凭证串，写入 HttpOnly Cookie。"""
    sig = hmac.new(_SECRET, device_id.encode("utf-8"), hashlib.sha256).hexdigest()[:32]
    return f"{device_id}.{sig}"


def verify_device(token: str) -> str | None:
    """校验签名，返回绑定的 device_id；无效返回 None。"""
    if not token or "." not in token:
        return None
    did, sig = token.rsplit(".", 1)
    if not valid_device_id(did):
        return None
    expect = hmac.new(_SECRET, did.encode("utf-8"), hashlib.sha256).hexdigest()[:32]
    return did if hmac.compare_digest(sig, expect) else None
