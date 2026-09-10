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


class ProfileCreate(ApiSchema):
    name: str
    age: Optional[int] = None
    sex: Optional[str] = None
    height_cm: Optional[float] = None
    weight_kg: Optional[float] = None
    indicators: dict[str, Any] = Field(default_factory=dict)
    chronic: list[str] = Field(default_factory=list)
    allergens: list[str] = Field(default_factory=list)
    preferences: dict[str, Any] = Field(default_factory=dict)
    nutrition_goals: dict[str, Any] = Field(default_factory=dict)


class ProfileUpdate(ProfileCreate):
    pass


class ProfileOut(ProfileCreate):
    id: str
    owner_id: str
    bmi: Optional[float] = None
    updated_at: Optional[str] = None


class ProfileListResponse(BaseModel):
    items: list[ProfileOut]
    total: int
    page: int
    page_size: int


class SingleMealRequest(ApiSchema):
    profile_id: str
    meal_type: str = "lunch"
    target_calories: Optional[int] = None
    temp_allergens: list[str] = Field(default_factory=list)
    temp_preferences: dict[str, Any] = Field(default_factory=dict)


class MultiPersonMenuRequest(ApiSchema):
    group_profile_ids: list[str] = Field(..., min_length=2, max_length=20)
    num_dishes: int = Field(8, ge=4, le=20)
    ratio_cold_warm: float = Field(0.3, ge=0.0, le=1.0)
    ratio_meat_veg: float = Field(0.6, ge=0.0, le=1.0)
    target_calories_per_person: Optional[int] = None


class DishItem(ApiSchema):
    recipe_id: str
    name: str
    category: str
    ingredients: list[str]
    nutrition: dict[str, Any]


class MealPlanOut(ApiSchema):
    id: str
    kind: str
    dishes: list[DishItem]
    total_nutrition: dict[str, Any]
    per_person_nutrition: list[dict[str, Any]] = Field(default_factory=list)
    blacklist_applied: list[str] = Field(default_factory=list)
    notes: str = ""


class DialogTurnRequest(ApiSchema):
    session_key: str
    utterance: str
    profile_ids: list[str] = Field(default_factory=list)
    profile_id: Optional[str] = None
    user_id: Optional[str] = None
    current_menu_state: Optional[dict[str, Any]] = None
    request_kind: str = Field("single", pattern="^(single|multi)$")
    turn: int = 1


class DialogTurnResponse(ApiSchema):
    response: str
    menu_changed: bool = False
    new_menu: Optional[MealPlanOut] = None
    conflict_warnings: list[str] = Field(default_factory=list)
    needs_confirmation: bool = False
    clarification_questions: list[str] = Field(default_factory=list)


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


class RecipeFilterRequest(ApiSchema):
    keyword: str = ""
    cuisines: list[str] = Field(default_factory=list)
    categories: list[str] = Field(default_factory=list)
    suitable_for: list[str] = Field(default_factory=list)
    page: int = 1
    page_size: int = 20


class AuditLogFilter(ApiSchema):
    level: Optional[str] = None
    category: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    page: int = 1
    page_size: int = 20


class RecipeCreate(ApiSchema):
    name: str
    ingredients: list[str]
    steps: str
    allergens: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    cuisine: str = ""
    category: str = ""
    nutrition: dict[str, Any] = Field(default_factory=dict)
    suitable_for: list[str] = Field(default_factory=list)
    forbidden_conditions: list[str] = Field(default_factory=list)


class RecipeUpdate(ApiSchema):
    name: Optional[str] = None
    ingredients: Optional[list[str]] = None
    steps: Optional[str] = None
    allergens: Optional[list[str]] = None
    tags: Optional[list[str]] = None
    cuisine: Optional[str] = None
    category: Optional[str] = None
    nutrition: Optional[dict[str, Any]] = None
    suitable_for: Optional[list[str]] = None
    forbidden_conditions: Optional[list[str]] = None
    is_active: Optional[bool] = None


class RecipeOut(RecipeCreate):
    recipe_id: str
    is_active: bool = True
    created_at: Optional[str] = None


class RecipeListResponse(BaseModel):
    items: list[RecipeOut]
    total: int
    page: int
    page_size: int


class BlacklistConfig(ApiSchema):
    global_allergens: list[str] = Field(default_factory=list)
    chronic_restrictions: dict[str, list[str]] = Field(default_factory=dict)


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
    id: Optional[int] = None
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


class EvalProfileImport(ApiSchema):
    profiles: list[dict[str, Any]]


class EvalTurnRequest(ApiSchema):
    session_id: str
    turn: int
    utterance: str
    session_state: Optional[dict[str, Any]] = None


class EvalMultiDialogRequest(ApiSchema):
    session_id: str
    turns: list[dict[str, str]] = Field(default_factory=list)


class EvalComplianceCheckRequest(ApiSchema):
    plan_id: str
