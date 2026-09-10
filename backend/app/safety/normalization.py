"""Chinese ingredient normalization and allergen-family expansion."""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping


DEFAULT_INGREDIENT_ALIASES: dict[str, str] = {
    "花生米": "花生",
    "落花生": "花生",
    "花生酱": "花生",
    "牛乳": "牛奶",
    "鲜奶": "牛奶",
    "奶粉": "牛奶",
    "鸡卵": "鸡蛋",
    "蛋液": "鸡蛋",
    "虾仁": "虾",
    "明虾": "虾",
    "基围虾": "虾",
    "蟹肉": "螃蟹",
    "大闸蟹": "螃蟹",
    "小麦粉": "小麦",
    "面粉": "小麦",
    "芝麻酱": "芝麻",
    "黄豆": "大豆",
    "豆浆": "大豆",
    "豆腐": "大豆",
    "核桃仁": "核桃",
    "腰果仁": "腰果",
}

DEFAULT_ALLERGEN_FAMILIES: dict[str, frozenset[str]] = {
    "花生": frozenset({"花生"}),
    "乳制品": frozenset({"牛奶", "乳制品", "乳清", "奶酪", "黄油"}),
    "蛋类": frozenset({"鸡蛋", "鸭蛋", "鹅蛋", "蛋类"}),
    "甲壳类": frozenset({"虾", "螃蟹", "龙虾", "甲壳类"}),
    "贝类": frozenset({"扇贝", "牡蛎", "蛤蜊", "贝类"}),
    "鱼类": frozenset({"鱼", "鱼类"}),
    "麸质": frozenset({"小麦", "大麦", "黑麦", "麸质"}),
    "大豆": frozenset({"大豆"}),
    "芝麻": frozenset({"芝麻"}),
    "坚果": frozenset({"核桃", "腰果", "杏仁", "榛子", "开心果", "坚果"}),
}

_DECORATION_RE = re.compile(r"[\s\-_、，,。/（）()]+")


class IngredientNormalizer:
    """Normalizes aliases while preserving an explicit, injectable vocabulary."""

    def __init__(
        self,
        aliases: Mapping[str, str] | None = None,
        allergen_families: Mapping[str, Iterable[str]] | None = None,
    ) -> None:
        self._aliases = {self._clean(k): self._clean(v) for k, v in (aliases or DEFAULT_INGREDIENT_ALIASES).items()}
        raw_families = allergen_families or DEFAULT_ALLERGEN_FAMILIES
        self._families = {
            self._clean(family): frozenset(self.normalize(item) for item in members)
            for family, members in raw_families.items()
        }

    @staticmethod
    def _clean(value: str) -> str:
        return _DECORATION_RE.sub("", value.strip().lower())

    def normalize(self, value: str) -> str:
        cleaned = self._clean(value)
        return self._aliases.get(cleaned, cleaned)

    def expand_allergen(self, value: str) -> frozenset[str]:
        normalized = self.normalize(value)
        direct = self._families.get(normalized)
        if direct is not None:
            return direct | {normalized}
        for family, members in self._families.items():
            if normalized in members:
                return members | {family, normalized}
        return frozenset({normalized})

    def normalize_many(self, values: Iterable[str]) -> frozenset[str]:
        return frozenset(self.normalize(value) for value in values if value and value.strip())

    def ingredient_entities(self, values: Iterable[str]) -> frozenset[str]:
        """Extract known canonical entities from ingredient descriptions such as ``花生油10克``."""
        entities: set[str] = set()
        known = set(self._aliases) | set(self._aliases.values())
        known.update(self._families)
        for members in self._families.values():
            known.update(members)
        for value in values:
            normalized = self.normalize(value)
            if not normalized:
                continue
            entities.add(normalized)
            for token in known:
                if token and token in normalized:
                    entities.add(self.normalize(token))
        return frozenset(entities)

    def expand_allergens(self, values: Iterable[str]) -> frozenset[str]:
        expanded: set[str] = set()
        for value in values:
            expanded.update(self.expand_allergen(value))
        return frozenset(expanded)
