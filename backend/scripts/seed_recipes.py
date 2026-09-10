"""Seed recipes into the JSON store on first run."""
import json
from pathlib import Path
import subprocess
import sys


def seed_if_empty():
    recipes_path = Path("/app/data/recipes.json")
    if not recipes_path.exists() or recipes_path.stat().st_size == 0:
        print("No recipes found, generating...")
        result = subprocess.run(
            [sys.executable, "/app/scripts/generate_recipes.py"],
            capture_output=True, text=True
        )
        print(result.stdout)
        if result.returncode != 0:
            print(result.stderr)
    else:
        print(f"✓ Found {recipes_path.stat().st_size} bytes in recipes.json")
    
    # Also ensure faiss_index directory exists
    faiss_dir = Path("/data/faiss_index")
    faiss_dir.mkdir(parents=True, exist_ok=True)
    print(f"✓ FAISS index directory ready at {faiss_dir}")


if __name__ == "__main__":
    seed_if_empty()
