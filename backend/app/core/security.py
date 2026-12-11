"""JWT + password hashing utilities."""
from datetime import datetime, timedelta, timezone
from typing import Optional
from jose import jwt, JWTError
from passlib.context import CryptContext
from pydantic import BaseModel
from .config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class TokenPayload(BaseModel):
    sub: str
    role: str
    exp: Optional[datetime] = None
    # 签发时间：改密后用于让此前签发的 token 立即失效（旧 token 无该字段，按兼容处理）
    iat: Optional[int] = None


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)


def create_access_token(user_id: str, role: str = "user", minutes: int = settings.ACCESS_TOKEN_EXPIRE_MINUTES) -> str:
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=minutes)
    data = {"sub": user_id, "role": role, "exp": expire, "iat": int(now.timestamp())}
    return jwt.encode(data, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> TokenPayload:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        iat = payload.get("iat")
        return TokenPayload(
            sub=payload["sub"],
            role=payload["role"],
            exp=payload.get("exp"),
            iat=int(iat) if iat is not None else None,
        )
    except JWTError as e:
        raise ValueError(f"Invalid token: {e}") from e
