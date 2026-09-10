"""Nutrition dependency contracts."""
from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from .models import IngredientPortion, NutritionReport


class NutritionCalculatorPort(Protocol):
    def calculate(self, ingredients: Sequence[IngredientPortion]) -> NutritionReport: ...
