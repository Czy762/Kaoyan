"""忘记密码：重置申请 + 一次性重置码。

项目没有邮件/短信通道，用户表也没有邮箱字段，所以不做"邮件链接自助重置"
（那样只能做一个永远发不出信的按钮）。这里走一条真能跑通的闭环：

    用户提交申请 → 管理员核对身份后发放一次性码 → 用户凭码自助改密

安全约束：
- 重置码只在发放时返回一次明文，库里只存 sha256
- 30 分钟过期，只能使用一次，连续错 5 次直接作废
- 提交申请时无论账号是否存在都返回同一句提示，避免账号枚举

时间统一用 naive UTC 存取：Mongo 读回来的 datetime 不带时区，
与 aware 的 utcnow() 直接相减会抛异常（kb_health 里踩过同样的坑）。
"""
from __future__ import annotations

import hashlib
import logging
import secrets
import uuid
from datetime import datetime, timedelta
from typing import Any

logger = logging.getLogger(__name__)

COLLECTION = "password_reset_requests"

CODE_TTL_MINUTES = 30
MAX_CODE_ATTEMPTS = 5
CODE_LENGTH = 8
# 去掉 I/O/0/1 等易混淆字符：管理员口头或微信转述重置码时不会听错
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"

STATUS_PENDING = "pending"
STATUS_ISSUED = "issued"
STATUS_USED = "used"
STATUS_REJECTED = "rejected"

# 同一账号短时间内重复提交只保留一条申请，避免管理端被刷屏
DUPLICATE_WINDOW_MINUTES = 5

_SUBMIT_HINT = (
    "申请已提交。管理员核对身份后会给你一次性重置码（有效期 30 分钟）；"
    "若账号信息有误，管理员会联系你确认。"
)


def _now() -> datetime:
    """naive UTC，与 Mongo 读回的时间字段同一口径。"""
    return datetime.utcnow()


def _coll(mongo: Any):
    return mongo[COLLECTION]


def _hash_code(code: str) -> str:
    return hashlib.sha256(code.strip().encode("utf-8")).hexdigest()


def _gen_code() -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))


def _iso(value: Any) -> str | None:
    if isinstance(value, datetime):
        return value.replace(microsecond=0).isoformat() + "Z"
    return None


def _out(doc: dict) -> dict:
    """管理端列表用的字段（永不含 code_hash）。"""
    return {
        "id": doc.get("id"),
        "username": doc.get("username", ""),
        "user_exists": bool(doc.get("user_id")),
        "contact": doc.get("contact", ""),
        "note": doc.get("note", ""),
        "status": doc.get("status", STATUS_PENDING),
        "created_at": _iso(doc.get("created_at")),
        "issued_at": _iso(doc.get("issued_at")),
        "expires_at": _iso(doc.get("code_expires_at")),
        "used_at": _iso(doc.get("used_at")),
        "handled_by": doc.get("handled_by", ""),
        "failed_attempts": int(doc.get("failed_attempts", 0) or 0),
    }


async def submit_request(
    mongo: Any,
    *,
    username: str,
    contact: str = "",
    note: str = "",
    ip: str = "",
) -> dict:
    """登记一条重置申请。不泄露账号是否存在。"""
    username = (username or "").strip()
    if not username:
        raise ValueError("请输入账号")

    coll = _coll(mongo)
    now = _now()

    # 重复提交折叠：窗口内已有未处理申请，就不再新建一条
    recent = await coll.find_one(
        {
            "username": username,
            "status": {"$in": [STATUS_PENDING, STATUS_ISSUED]},
            "created_at": {"$gte": now - timedelta(minutes=DUPLICATE_WINDOW_MINUTES)},
        },
        sort=[("created_at", -1)],
    )
    user = await mongo.users.find_one({"username": username}, {"_id": 1, "id": 1})
    if recent:
        return {
            "ok": True,
            "duplicated": True,
            "request_id": recent.get("id"),
            "message": _SUBMIT_HINT,
        }

    doc = {
        "id": str(uuid.uuid4()),
        "username": username,
        "user_id": (user or {}).get("id"),
        "contact": (contact or "").strip()[:128],
        "note": (note or "").strip()[:300],
        "ip": ip or "",
        "status": STATUS_PENDING,
        "code_hash": None,
        "code_expires_at": None,
        "failed_attempts": 0,
        "created_at": now,
        "updated_at": now,
    }
    await coll.insert_one(doc)
    logger.info("收到密码重置申请 username=%s ip=%s", username, ip)
    return {
        "ok": True,
        "duplicated": False,
        "request_id": doc["id"],
        "message": _SUBMIT_HINT,
    }


async def list_requests(mongo: Any, *, status: str | None = None, limit: int = 50) -> dict:
    coll = _coll(mongo)
    query: dict[str, Any] = {}
    if status:
        query["status"] = status
    cursor = coll.find(query, {"_id": 0}).sort("created_at", -1).limit(max(1, min(limit, 200)))
    items = [_out(doc) async for doc in cursor]
    pending = await coll.count_documents({"status": STATUS_PENDING})
    return {"items": items, "pending": pending}


async def issue_code(mongo: Any, *, request_id: str, admin_id: str) -> dict:
    """管理员发码。明文只在本次响应里出现一次，库里仅存哈希。"""
    coll = _coll(mongo)
    doc = await coll.find_one({"id": request_id})
    if not doc:
        raise ValueError("申请不存在")
    if doc.get("status") == STATUS_USED:
        raise ValueError("该申请已完成重置，无需再发码")

    code = _gen_code()
    now = _now()
    await coll.update_one(
        {"id": request_id},
        {
            "$set": {
                "status": STATUS_ISSUED,
                "code_hash": _hash_code(code),
                "code_expires_at": now + timedelta(minutes=CODE_TTL_MINUTES),
                "issued_at": now,
                "updated_at": now,
                "failed_attempts": 0,
                "handled_by": admin_id,
            }
        },
    )
    logger.info("管理员 %s 为申请 %s(%s) 发放重置码", admin_id, request_id, doc.get("username"))
    return {
        "ok": True,
        "request_id": request_id,
        "username": doc.get("username", ""),
        "code": code,
        "expires_at": _iso(now + timedelta(minutes=CODE_TTL_MINUTES)),
        "ttl_minutes": CODE_TTL_MINUTES,
    }


async def reject_request(mongo: Any, *, request_id: str, admin_id: str) -> dict:
    coll = _coll(mongo)
    doc = await coll.find_one({"id": request_id})
    if not doc:
        raise ValueError("申请不存在")
    await coll.update_one(
        {"id": request_id},
        {
            "$set": {
                "status": STATUS_REJECTED,
                "code_hash": None,
                "code_expires_at": None,
                "updated_at": _now(),
                "handled_by": admin_id,
            }
        },
    )
    return {"ok": True}


async def confirm_reset(mongo: Any, *, username: str, code: str, new_password: str) -> dict:
    """凭重置码改密。失败抛 ValueError（消息可直接展示给用户）。"""
    from ..core.security import get_password_hash

    username = (username or "").strip()
    code = (code or "").strip().upper()
    if not username or not code:
        raise ValueError("请填写账号和重置码")

    coll = _coll(mongo)
    ticket = await coll.find_one(
        {"username": username, "status": STATUS_ISSUED},
        sort=[("issued_at", -1)],
    )
    if not ticket:
        raise ValueError("没有可用的重置码，请先在登录页提交重置申请")

    now = _now()
    expires_at = ticket.get("code_expires_at")
    if isinstance(expires_at, datetime) and now > expires_at:
        await coll.update_one(
            {"id": ticket["id"]},
            {"$set": {"status": STATUS_REJECTED, "code_hash": None, "updated_at": now}},
        )
        raise ValueError("重置码已过期（有效期 %d 分钟），请重新申请" % CODE_TTL_MINUTES)

    attempts = int(ticket.get("failed_attempts", 0) or 0)
    if attempts >= MAX_CODE_ATTEMPTS:
        raise ValueError("重置码错误次数过多，已作废，请重新申请")

    expected = str(ticket.get("code_hash") or "")
    if not expected or not secrets.compare_digest(_hash_code(code), expected):
        attempts += 1
        update: dict[str, Any] = {"failed_attempts": attempts, "updated_at": now}
        if attempts >= MAX_CODE_ATTEMPTS:
            update["status"] = STATUS_REJECTED
            update["code_hash"] = None
        await coll.update_one({"id": ticket["id"]}, {"$set": update})
        left = MAX_CODE_ATTEMPTS - attempts
        raise ValueError(
            "重置码不正确，已作废，请重新申请" if left <= 0 else f"重置码不正确，还可尝试 {left} 次"
        )

    user = await mongo.users.find_one({"username": username}, {"_id": 1, "id": 1, "role": 1})
    if not user:
        raise ValueError("账号不存在")

    await mongo.users.update_one(
        {"id": user["id"]},
        {
            "$set": {
                "password_hash": get_password_hash(new_password),
                "password_changed_at": now,
                "updated_at": now,
            }
        },
    )
    await coll.update_one(
        {"id": ticket["id"]},
        {
            "$set": {
                "status": STATUS_USED,
                "code_hash": None,
                "code_expires_at": None,
                "used_at": now,
                "updated_at": now,
            }
        },
    )
    # 同账号其它待处理申请一并关闭，避免旧码继续可用
    await coll.update_many(
        {"username": username, "status": {"$in": [STATUS_PENDING, STATUS_ISSUED]}, "id": {"$ne": ticket["id"]}},
        {"$set": {"status": STATUS_REJECTED, "code_hash": None, "updated_at": now}},
    )
    logger.info("用户 %s 通过重置码完成密码重置", username)
    return {"ok": True, "user_id": user["id"], "role": user.get("role", "user")}
