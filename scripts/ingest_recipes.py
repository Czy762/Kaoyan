"""
Load data/sample_recipes.json and ingest into pipeline's Milvus docstore.
Each recipe JSON should contain:
- id, name, ingredients (list), steps (str), nutrition (dict)
We also set metadata fields for filtering: ingredients, allergens, tags, cuisine
"""
import json
from app.pipeline import RAGPipeline
import os

DATA_FILE = os.path.join("data","sample_recipes.json")


def load_samples():
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def transform(recipe):
    text = recipe.get("steps", "")
    meta = {
        "name": recipe.get("name"),
        "ingredients": ",".join(recipe.get("ingredients", [])),
        "allergens": ",".join(recipe.get("allergens", [])),
        "tags": ",".join(recipe.get("tags", [])),
        "cuisine": recipe.get("cuisine", ""),
        "nutrition": recipe.get("nutrition", {})
    }
    return {"id": recipe.get("id"), "name": recipe.get("name"), "text": text, "metadata": meta}


def main():
    rp = RAGPipeline()
    recipes = load_samples()
    docs = [transform(r) for r in recipes]
    rp.ingest_documents(docs)
    print(f"Ingested {len(docs)} recipes")


if __name__ == "__main__":
    main()
