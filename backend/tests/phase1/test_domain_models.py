"""Contract tests for the canonical Phase 1 domain boundary."""
from __future__ import annotations

import inspect
import sys
from types import ModuleType, SimpleNamespace

import pytest
from pydantic import ValidationError

from app.domain.models import (
    ConversationState,
    MedicalReport,
    MealPlan,
    MemoryItem,
    NutritionBasis,
    Profile,
    Recipe,
)
from app.domain.repositories import (
    ConversationRepository,
    PlanRepository,
    ProfileRepository,
    RecipeRepository,
)
from app.schemas import DishItem, RecipeOut


if "openai" not in sys.modules:
    openai_stub = ModuleType("openai")
    openai_stub.AsyncOpenAI = object
    sys.modules["openai"] = openai_stub

from app.routers import recommendation
from app.schemas import SingleMealRequest
from app.services.rag_recommender import RagRecommender


def _nutrition() -> dict[str, object]:
    return {
        "basis_type": "per_100g",
        "basis_amount_g": 100,
        "source": "food-composition-table",
        "confidence": 0.95,
        "protein_g": 20,
    }


def test_recipe_requires_canonical_id_and_nutrition_basis() -> None:
    with pytest.raises(ValidationError):
        Recipe.model_validate({"name": "清蒸鱼", "nutrition": {"protein_g": 20}})

    recipe = Recipe.model_validate(
        {"recipe_id": "recipe-1", "name": "清蒸鱼", "nutrition": _nutrition()}
    )
    assert recipe.recipe_id == "recipe-1"
    assert recipe.nutrition.basis_amount_g == 100


def test_recipe_rejects_legacy_id_alias() -> None:
    with pytest.raises(ValidationError):
        Recipe.model_validate(
            {"id": "recipe-1", "name": "清蒸鱼", "nutrition": _nutrition()}
        )


def test_nutrition_basis_requires_its_provenance_fields() -> None:
    with pytest.raises(ValidationError):
        NutritionBasis.model_validate({"protein_g": 20})


def test_profile_uses_height_cm_not_height() -> None:
    profile = Profile.model_validate(
        {
            "id": "profile-1",
            "owner_id": "user-1",
            "name": "测试用户",
            "height_cm": 170,
            "weight_kg": 65,
        }
    )
    assert profile.height_cm == 170
    assert "height" not in profile.model_dump()

    with pytest.raises(ValidationError):
        Profile.model_validate(
            {
                "id": "profile-1",
                "owner_id": "user-1",
                "name": "测试用户",
                "height": 170,
            }
        )


def test_recipe_api_schemas_require_recipe_id_and_reject_legacy_identifiers() -> None:
    recipe = RecipeOut.model_validate(
        {
            "recipe_id": "recipe-1",
            "name": "清蒸鱼",
            "ingredients": ["鱼"],
            "steps": "蒸熟",
        }
    )
    dish = DishItem.model_validate(
        {
            "recipe_id": "recipe-1",
            "name": "清蒸鱼",
            "category": "main",
            "ingredients": ["鱼"],
            "nutrition": {},
        }
    )

    assert recipe.recipe_id == "recipe-1"
    assert dish.recipe_id == "recipe-1"
    with pytest.raises(ValidationError):
        RecipeOut.model_validate(
            {"id": "recipe-1", "name": "清蒸鱼", "ingredients": ["鱼"], "steps": "蒸熟"}
        )
    with pytest.raises(ValidationError):
        DishItem.model_validate(
            {
                "dish_id": "recipe-1",
                "name": "清蒸鱼",
                "category": "main",
                "ingredients": ["鱼"],
                "nutrition": {},
            }
        )


@pytest.mark.anyio
async def test_single_plan_cache_uses_canonical_recipe_ids(monkeypatch: pytest.MonkeyPatch) -> None:
    class Result:
        async def fetchone(self) -> dict[str, object]:
            return {
                "id": "profile-1",
                "name": "测试用户",
                "age": None,
                "sex": None,
                "chronic": "[]",
                "allergens": "[]",
                "preferences": "{}",
                "nutrition_goals": "{}",
            }

    class Database:
        inserted_params: tuple[object, ...] | None = None

        async def execute(self, query: str, params: tuple[object, ...]) -> Result | None:
            if query.lstrip().startswith("SELECT"):
                return Result()
            self.inserted_params = params
            return None

        async def commit(self) -> None:
            return None

    class Recommender:
        async def recommend_single(self, profile: dict[str, object]) -> dict[str, object]:
            return {
                "dishes": [
                    {
                        "id": "recipe-1",
                        "name": "清蒸鱼",
                        "category": "main",
                        "ingredients": ["鱼"],
                        "nutrition": {},
                    }
                ],
                "total_nutrition": {},
                "blacklist_applied": [],
                "notes": "",
            }

    class Cache:
        plan: dict[str, object] | None = None

        async def set_plan(self, plan_id: str, data: dict[str, object]) -> None:
            self.plan = data

    fake_cache = Cache()
    monkeypatch.setattr(recommendation, "get_recommender", lambda: Recommender())
    monkeypatch.setattr(recommendation, "cache", fake_cache)

    response = await recommendation.single_meal(
        SingleMealRequest(profile_id="profile-1"),
        current_user={"user_id": "user-1"},
        db=Database(),
    )

    assert response.dishes[0].recipe_id == "recipe-1"
    assert fake_cache.plan is not None
    assert fake_cache.plan["dishes"] == [
        {
            "recipe_id": "recipe-1",
            "name": "清蒸鱼",
            "category": "main",
            "ingredients": ["鱼"],
            "nutrition": {},
        }
    ]


@pytest.mark.anyio
async def test_dialog_menu_context_includes_canonical_recipe_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    class Completions:
        async def create(self, **kwargs: object):
            captured["messages"] = kwargs["messages"]

            async def stream():
                yield SimpleNamespace(
                    choices=[SimpleNamespace(delta=SimpleNamespace(content="已记录"))]
                )

            return stream()

    fake_client = SimpleNamespace(chat=SimpleNamespace(completions=Completions()))
    recommender = RagRecommender()

    async def get_client() -> object:
        return fake_client

    monkeypatch.setattr(recommender, "_get_client", get_client)

    _ = [
        chunk
        async for chunk in recommender.stream_dialog_response(
            "换菜",
            {"history": []},
            [{"recipe_id": "recipe-1", "name": "清蒸鱼"}],
        )
    ]

    prompt = captured["messages"][1]["content"]
    assert '"recipe_id": "recipe-1"' in prompt
    assert '"id": null' not in prompt


def test_domain_models_use_independent_mutable_defaults() -> None:
    first = Profile(id="profile-1", owner_id="user-1", name="甲")
    second = Profile(id="profile-2", owner_id="user-1", name="乙")
    first.chronic_conditions.append("hypertension")
    first.indicators["sodium_mg"] = 1500

    assert second.chronic_conditions == []
    assert second.indicators == {}


def test_remaining_canonical_models_parse_explicit_payloads() -> None:
    memory = MemoryItem.model_validate(
        {"id": "memory-1", "conversation_id": "conversation-1", "content": "avoid peanuts"}
    )
    conversation = ConversationState.model_validate(
        {"id": "conversation-1", "owner_id": "user-1", "memory_items": [memory]}
    )
    plan = MealPlan.model_validate(
        {"id": "plan-1", "owner_id": "user-1", "recipe_ids": ["recipe-1"]}
    )
    report = MedicalReport.model_validate(
        {"id": "report-1", "profile_id": "profile-1", "summary": "stable"}
    )

    assert conversation.memory_items == [memory]
    assert plan.recipe_ids == ["recipe-1"]
    assert report.summary == "stable"


@pytest.mark.parametrize(
    ("repository", "method_names"),
    [
        (RecipeRepository, ("get", "get_enabled", "upsert_many")),
        (ProfileRepository, ("get_owned", "list_owned")),
        (PlanRepository, ("get_owned", "save")),
        (ConversationRepository, ("get_owned", "save")),
    ],
)
def test_repository_protocols_expose_only_async_public_methods(
    repository: type[object], method_names: tuple[str, ...]
) -> None:
    assert repository._is_protocol
    assert all(inspect.iscoroutinefunction(getattr(repository, name)) for name in method_names)
    public_methods = {
        name
        for name, value in repository.__dict__.items()
        if not name.startswith("_") and callable(value)
    }
    assert public_methods == set(method_names)


def test_repository_method_signatures_use_canonical_identifiers() -> None:
    assert tuple(inspect.signature(RecipeRepository.get).parameters) == ("self", "recipe_id")
    assert tuple(inspect.signature(ProfileRepository.get_owned).parameters) == (
        "self",
        "profile_id",
        "owner_id",
    )
    assert tuple(inspect.signature(PlanRepository.get_owned).parameters) == (
        "self",
        "plan_id",
        "owner_id",
    )
    assert tuple(inspect.signature(ConversationRepository.get_owned).parameters) == (
        "self",
        "conversation_id",
        "owner_id",
    )
