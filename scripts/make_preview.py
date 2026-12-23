"""Read pasted recipes into web/src/preview-recipes.json, for `npm run build:preview`.

Usage: python scripts/make_preview.py [recipes.json]
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from server.ingredients import parse_ingredients  # noqa: E402
from server.steps import parse_steps  # noqa: E402

source = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "scripts" / "sample-recipes.json"
recipes = []
for number, pasted in enumerate(json.loads(source.read_text("utf-8")), 1):
    ingredients = parse_ingredients(pasted["ingredients"])
    steps = parse_steps(pasted["instructions"], ingredients)
    recipes.append({"id": number, "title": pasted["title"], "servings": pasted["servings"], "ingredients": ingredients, "steps": steps})
items = [{"recipe_id": r["id"], "servings": r["servings"], "early": {}} for r in recipes]
data = {"recipes": recipes, "meal": {"serve_at": None, "items": items, "accepted": []}}
(ROOT / "web" / "src" / "preview-recipes.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", "utf-8")
