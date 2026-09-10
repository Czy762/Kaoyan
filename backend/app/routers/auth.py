"""Auth router: register, login, logout, change password, get current user."""
from __future__ import annotations
from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import uuid

from ..core.config import settings
from ..core.security import create_access_token, decode_access_token, get_password_hash, verify_password
from ..core.mongo_db import get_mongo
from ..schemas import LoginRequest, RegisterRequest, TokenResponse, ChangePasswordRequest, UserInfoOut
from ..services.cache_service import cache
from .runtime_common import mongo_from, utcnow

router = APIRouter(prefix="/api/auth", tags=["认证"])
security = HTTPBearer(auto_error=False)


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
        return {"user_id": payload.sub, "role": payload.role, "exp": payload.exp}
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=f"Token无效: {e}")


def require_admin(current_user: dict = Depends(get_current_user)) -> dict:
    if current_user["role"] != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="需要管理员权限")
    return current_user


@router.post("/register", response_model=TokenResponse)
async def register(req: RegisterRequest, request: Request):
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
    
    token = create_access_token({"sub": user_id, "role": "user"})
    return TokenResponse(access_token=token, token_type="bearer", role="user", user_id=user_id)


@router.post("/login", response_model=TokenResponse)
async def login(req: LoginRequest):
    mongo = await get_mongo().__anext__()
    # Find user in MongoDB
    user = await mongo.users.find_one({"username": req.username})
    if not user or not verify_password(req.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    if user.get("frozen"):
        raise HTTPException(status_code=403, detail="账号已被冻结")
    
    token = create_access_token(user["id"], user["role"])
    return TokenResponse(
        access_token=token,
        token_type="bearer",
        role=user["role"],
        user_id=user["id"],
        display_name=user.get("display_name"),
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
        created_at=user.get("created_at"),
    )


@router.post("/change-password")
async def change_password(req: ChangePasswordRequest, request: Request, current_user: dict = Depends(get_current_user)):
    mongo = mongo_from(request)
    user = await mongo.users.find_one({"id": current_user["user_id"]})
    if not user or not verify_password(req.old_password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="原密码错误")
    
    new_hash = get_password_hash(req.new_password)
    await mongo.users.update_one(
        {"id": current_user["user_id"]},
        {"$set": {"password_hash": new_hash, "updated_at": utcnow()}}
    )
    return {"ok": True}


@router.post("/logout")
async def logout(current_user: dict = Depends(get_current_user)):
    if settings.REDIS_HOST:
        try:
            token = current_user.get("token", "")
            if token:
                await cache.blacklist_token(token)
        except Exception:
            pass
    return {"ok": True}
