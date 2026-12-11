"""Schema definitions for API request/response validation."""
from __future__ import annotations
from typing import Any, Optional
from pydantic import BaseModel, ConfigDict, Field


class ApiSchema(BaseModel):
    """Strict request and response schema base for explicit API fields."""

    model_config = ConfigDict(extra="forbid")


class LoginRequest(ApiSchema):
    username: str = Field(..., min_length=3, max_length=64)
    password: str = Field(..., min_length=6, max_length=128)
    role: str = "user"


class WeChatLoginRequest(ApiSchema):
    """微信小程序登录：wx.login 获取的临时 code，服务端换取 openid 后签发同款 JWT。"""
    code: str = Field(..., min_length=1, max_length=128)
    display_name: str = Field(default="", max_length=64)


class RegisterRequest(ApiSchema):
    username: str = Field(..., min_length=3, max_length=64)
    password: str = Field(..., min_length=6, max_length=128)
    display_name: str = ""


class TokenResponse(ApiSchema):
    access_token: str
    token_type: str = "bearer"
    role: str
    user_id: str
    display_name: Optional[str] = None


class ChangePasswordRequest(ApiSchema):
    old_password: str
    new_password: str = Field(..., min_length=6)


class UserInfoOut(ApiSchema):
    id: str
    username: str
    role: str
    display_name: str
    frozen: bool


class UserAdminOut(ApiSchema):
    id: str
    username: str
    role: str
    display_name: str
    frozen: bool
    created_at: Optional[str] = None


class FreezeUserRequest(ApiSchema):
    frozen: bool


class ResetPasswordRequest(ApiSchema):
    password: str = Field(..., min_length=6)


class PasswordResetSubmitRequest(ApiSchema):
    """忘记密码：提交重置申请（不需要登录）。"""

    username: str = Field(..., min_length=1, max_length=64)
    contact: str = Field(default="", max_length=128)
    note: str = Field(default="", max_length=300)


class PasswordResetConfirmRequest(ApiSchema):
    """忘记密码：用管理员发放的一次性重置码设置新密码。"""

    username: str = Field(..., min_length=1, max_length=64)
    code: str = Field(..., min_length=6, max_length=12)
    new_password: str = Field(..., min_length=6, max_length=128)


class AuditLogFilter(ApiSchema):
    level: Optional[str] = None
    category: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    page: int = 1
    page_size: int = 20


class PerformanceMetrics(ApiSchema):
    total_users: int
    total_knowledge_docs: int
    total_conversations: int
    avg_latency_ms: float
    p95_latency_ms: float
    latency_over_5s_pct: float
    violation_count_24h: int
    active_sessions_24h: int


class AuditLogEntry(ApiSchema):
    id: Optional[str] = None
    actor_id: Optional[str] = None
    level: str
    category: str
    message: str
    detail: str = ""
    created_at: Optional[str] = None


class AuditLogResponse(ApiSchema):
    items: list[AuditLogEntry]
    total: int
    page: int
    page_size: int
