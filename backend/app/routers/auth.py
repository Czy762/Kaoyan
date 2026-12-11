"""Auth router: register, login, logout, change password, get current user."""
from __future__ import annotations
import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from ..core.config import settings
from ..core.security import create_access_token, decode_access_token, get_password_hash, verify_password
from ..core.mongo_db import get_mongo
from ..schemas import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    ChangePasswordRequest,
    UserInfoOut,
    WeChatLoginRequest,
    PasswordResetSubmitRequest,
    PasswordResetConfirmRequest,
)
from ..services import password_reset as password_reset_service
from ..services.cache_service import cache
from .runtime_common import mongo_from, utcnow

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/auth", tags=["认证"])
security = HTTPBearer(auto_error=False)

# 登录限流：连续失败 _LOGIN_MAX_ATTEMPTS 次后锁定 _LOGIN_LOCK_SECONDS 秒
_LOGIN_MAX_ATTEMPTS = 5
_LOGIN_LOCK_SECONDS = 900
# 注册限流：同一 IP 每分钟最多 _REGISTER_MAX_PER_MINUTE 次
_REGISTER_MAX_PER_MINUTE = 10


def _validate_password_strength(password: str) -> str | None:
    """校验密码强度：至少 6 位，且同时包含字母与数字。返回错误信息或 None。"""
    if len(password) < 6:
        return "密码长度至少 6 位"
    has_alpha = any(ch.isalpha() for ch in password)
    has_digit = any(ch.isdigit() for ch in password)
    if not (has_alpha and has_digit):
        return "密码需同时包含字母和数字"
    return None


def _client_ip(request: Request) -> str:
    return (request.client.host if request.client else "unknown") or "unknown"


# 忘记密码相关限流（Redis 未启用时的进程内兜底，够挡住脚本刷）
_RESET_REQUEST_PER_HOUR = 5
_RESET_CONFIRM_PER_10MIN = 10
_rate_hits: dict[str, list[float]] = {}


def _rate_limited(bucket: str, key: str, limit: int, window_seconds: int) -> bool:
    """返回 True 表示已超限。简单的滑动窗口，键按 IP 区分。"""
    import time as _time

    now = _time.time()
    full_key = f"{bucket}:{key}"
    hits = [t for t in _rate_hits.get(full_key, []) if now - t < window_seconds]
    if len(hits) >= limit:
        _rate_hits[full_key] = hits
        return True
    hits.append(now)
    _rate_hits[full_key] = hits
    # 长期运行别让字典无限长
    if len(_rate_hits) > 2000:
        stale = [k for k, v in _rate_hits.items() if not v or now - v[-1] > window_seconds * 4]
        for k in stale:
            _rate_hits.pop(k, None)
    return False



async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> dict:
    """Extract and validate JWT token. Returns decoded user info."""
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="未登录")
    token = credentials.credentials
    # Check token blacklist
    if settings.REDIS_HOST:
        try:
            blacklisted = await cache.is_token_blacklisted(token)
            if blacklisted:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token已失效")
        except Exception:
            pass
    try:
        payload = decode_access_token(token)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=f"Token无效: {e}")

    # 改密（含忘记密码重置）后，此前签发的 token 必须立即失效
    if payload.iat is not None and settings.REDIS_HOST:
        try:
            changed_at = await cache.get_password_changed(payload.sub)
            if changed_at and payload.iat < changed_at:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="密码已变更，请重新登录",
                )
        except HTTPException:
            raise
        except Exception:
            pass

    return {"user_id": payload.sub, "role": payload.role, "exp": payload.exp}


def require_admin(current_user: dict = Depends(get_current_user)) -> dict:
    if current_user["role"] != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="需要管理员权限")
    return current_user


@router.post("/register", response_model=TokenResponse)
async def register(req: RegisterRequest, request: Request):
    # 后端密码强度校验（前端只校验长度，这里兜底）
    strength_error = _validate_password_strength(req.password)
    if strength_error:
        raise HTTPException(status_code=422, detail=strength_error)

    # 注册限流：同一 IP 每分钟最多 10 次，防止批量注册
    if settings.REDIS_HOST:
        try:
            attempts = await cache.rate_limit_incr(
                f"register:{_client_ip(request)}:{int(__import__('time').time() // 60)}",
                window_seconds=120,
            )
            if attempts > _REGISTER_MAX_PER_MINUTE:
                raise HTTPException(status_code=429, detail="注册过于频繁，请稍后再试")
        except HTTPException:
            raise
        except Exception:
            pass

    mongo = await get_mongo().__anext__()
    # Check if username exists
    existing = await mongo.users.find_one({"username": req.username})
    if existing:
        raise HTTPException(status_code=400, detail="用户名已存在")
    
    user_id = f"user-{uuid.uuid4().hex[:8]}"
    hash_pw = get_password_hash(req.password)
    
    # Insert into MongoDB
    await mongo.users.insert_one({
        "id": user_id,
        "username": req.username,
        "password_hash": hash_pw,
        "role": "user",
        "display_name": req.display_name or req.username,
        "frozen": 0,
        "created_at": utcnow(),
    })
    
    token = create_access_token(user_id, "user")
    return TokenResponse(access_token=token, token_type="bearer", role="user", user_id=user_id)


@router.post("/login", response_model=TokenResponse)
async def login(req: LoginRequest, request: Request):
    # 登录限流：同一 IP + 用户名连续失败 5 次，锁定 15 分钟（防暴力破解）
    rate_key = f"login:{_client_ip(request)}:{req.username}"
    if settings.REDIS_HOST:
        try:
            current_attempts = await cache.rate_limit_incr(rate_key, window_seconds=_LOGIN_LOCK_SECONDS)
            if current_attempts > _LOGIN_MAX_ATTEMPTS:
                raise HTTPException(status_code=429, detail="登录尝试次数过多，请 15 分钟后再试")
        except HTTPException:
            raise
        except Exception:
            pass

    mongo = await get_mongo().__anext__()
    # Find user in MongoDB
    user = await mongo.users.find_one({"username": req.username})
    if not user or not verify_password(req.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    if user.get("frozen"):
        raise HTTPException(status_code=403, detail="账号已被冻结")

    # 登录成功：清零失败计数
    if settings.REDIS_HOST:
        try:
            await cache.rate_limit_reset(rate_key)
        except Exception:
            pass

    token = create_access_token(user["id"], user["role"])
    return TokenResponse(
        access_token=token,
        token_type="bearer",
        role=user["role"],
        user_id=user["id"],
        display_name=user.get("display_name"),
    )


@router.post("/wechat-login", response_model=TokenResponse)
async def wechat_login(req: WeChatLoginRequest):
    """微信小程序一键登录：code -> openid -> 自动注册/登录，签发与 Web 端同款 JWT。"""
    import httpx

    if not settings.WECHAT_APPID or not settings.WECHAT_SECRET:
        raise HTTPException(status_code=503, detail="服务端未配置 WECHAT_APPID / WECHAT_SECRET，无法使用微信登录")

    params = {
        "appid": settings.WECHAT_APPID,
        "secret": settings.WECHAT_SECRET,
        "js_code": req.code,
        "grant_type": "authorization_code",
    }
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get("https://api.weixin.qq.com/sns/jscode2session", params=params)
        data = resp.json()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"微信登录服务暂不可用: {exc}")

    openid = data.get("openid")
    if not openid:
        errcode = data.get("errcode", "unknown")
        errmsg = data.get("errmsg", "")
        logger.warning("wechat code2session failed: %s %s", errcode, errmsg)
        raise HTTPException(status_code=401, detail=f"微信登录失败（errcode={errcode}）")

    mongo = await get_mongo().__anext__()
    # 幂等创建 openid 唯一稀疏索引（存量账号无 openid 不受影响）
    try:
        await mongo.users.create_index("openid", unique=True, sparse=True)
    except Exception:
        pass

    user = await mongo.users.find_one({"openid": openid})
    if user is None:
        # 微信用户自动注册：username 形如 wx_<openid 尾部>，避免与已有账号冲突
        suffix = openid[-12:] if len(openid) >= 12 else openid
        base_username = f"wx_{suffix}"
        username = base_username
        counter = 1
        while await mongo.users.find_one({"username": username}):
            username = f"{base_username}_{counter}"
            counter += 1
        user_id = f"user-{uuid.uuid4().hex[:8]}"
        display_name = req.display_name.strip() or f"微信用户{suffix[-4:]}"
        await mongo.users.insert_one({
            "id": user_id,
            "username": username,
            "openid": openid,
            "password_hash": "",
            "role": "user",
            "display_name": display_name,
            "frozen": 0,
            "created_at": utcnow(),
        })
    else:
        if user.get("frozen"):
            raise HTTPException(status_code=403, detail="账号已被冻结")
        user_id = user["id"]
        new_display = req.display_name.strip()
        if new_display:
            await mongo.users.update_one(
                {"id": user_id},
                {"$set": {"display_name": new_display}},
            )
            display_name = new_display
        else:
            display_name = user.get("display_name")

    token = create_access_token(user_id, "user")
    return TokenResponse(
        access_token=token,
        token_type="bearer",
        role="user",
        user_id=user_id,
        display_name=display_name,
    )


@router.get("/me", response_model=UserInfoOut)
async def get_me(current_user: dict = Depends(get_current_user)):
    mongo = await get_mongo().__anext__()
    user = await mongo.users.find_one({"id": current_user["user_id"]})
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    return UserInfoOut(
        id=user["id"],
        username=user["username"],
        role=user["role"],
        display_name=user.get("display_name"),
        frozen=bool(user.get("frozen", False)),
    )


@router.post("/password-reset/request")
async def request_password_reset(req: PasswordResetSubmitRequest, request: Request):
    """忘记密码第一步：提交重置申请（公开接口）。

    项目没有邮件通道，所以这里只登记申请，由管理员核对身份后发一次性码。
    账号是否存在返回同一句提示，避免被用来枚举用户名。
    """
    ip = _client_ip(request)
    if _rate_limited("pwdreset", ip, _RESET_REQUEST_PER_HOUR, 3600):
        raise HTTPException(status_code=429, detail="提交过于频繁，请稍后再试")

    mongo = await get_mongo().__anext__()
    try:
        result = await password_reset_service.submit_request(
            mongo, username=req.username, contact=req.contact, note=req.note, ip=ip
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return {"ok": True, "duplicated": result["duplicated"], "message": result["message"]}


@router.post("/password-reset/confirm")
async def confirm_password_reset(req: PasswordResetConfirmRequest, request: Request):
    """忘记密码第二步：用管理员发放的一次性重置码设置新密码（公开接口）。"""
    ip = _client_ip(request)
    if _rate_limited("pwdconfirm", ip, _RESET_CONFIRM_PER_10MIN, 600):
        raise HTTPException(status_code=429, detail="尝试过于频繁，请稍后再试")

    strength_error = _validate_password_strength(req.new_password)
    if strength_error:
        raise HTTPException(status_code=422, detail=strength_error)

    mongo = await get_mongo().__anext__()
    try:
        result = await password_reset_service.confirm_reset(
            mongo, username=req.username, code=req.code, new_password=req.new_password
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    # 让该用户所有旧会话下线（Redis 可用时生效，不可用则等自然过期）
    try:
        await cache.mark_password_changed(result["user_id"])
    except Exception:
        pass
    return {"ok": True, "role": result.get("role", "user"), "message": "密码已重置，请用新密码登录"}


@router.post("/change-password")
async def change_password(req: ChangePasswordRequest, request: Request, current_user: dict = Depends(get_current_user)):
    mongo = mongo_from(request)
    user = await mongo.users.find_one({"id": current_user["user_id"]})
    if not user or not verify_password(req.old_password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="原密码错误")
    
    strength_error = _validate_password_strength(req.new_password)
    if strength_error:
        raise HTTPException(status_code=422, detail=strength_error)

    new_hash = get_password_hash(req.new_password)
    await mongo.users.update_one(
        {"id": current_user["user_id"]},
        {"$set": {"password_hash": new_hash, "password_changed_at": utcnow(), "updated_at": utcnow()}}
    )
    # 其它设备上的旧 token 立即失效
    try:
        await cache.mark_password_changed(current_user["user_id"])
    except Exception:
        pass
    return {"ok": True}


@router.post("/logout")
async def logout(credentials: HTTPAuthorizationCredentials = Depends(security)):
    # 从请求头取原始 token 加入黑名单（get_current_user 返回体不含 token，登出后必须让旧 token 立即失效）
    if settings.REDIS_HOST:
        try:
            if credentials is not None and credentials.credentials:
                await cache.blacklist_token(credentials.credentials)
        except Exception:
            pass
    return {"ok": True}
