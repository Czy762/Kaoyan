"""Check recipes file paths."""
import json
from pathlib import Path

for p in ["/app/data/recipes.json", "/data/recipes.json"]:
    path = Path(p)
    print(f"{p}: exists={path.exists()}, size={path.stat().st_size if path.exists() else 0}")
    if path.exists():
        with open(path) as f:
            data = json.load(f)
        print(f"  Loaded {len(data)} recipes")
