"""Recipes saved by an earlier version can have their steps read again."""

from server import db
from server.ingredients import parse_ingredients
from server.steps import instructions_from, parse_steps

INGREDIENTS = "PITA:\n300 g flour\n200 g water\nDIP:\n400 g chickpeas\n2 cloves garlic, minced"
LINES = "PITA\nKnead the flour and water for 12 minutes.\nBake at 450°F for 8 minutes.\nDIP\nBoil the chickpeas for 60 minutes.\nBlend with the garlic."


def old_recipe(client):
    """A recipe as the first version kept it: no parts, and one job split in two."""
    step = {"kind": "hands", "minutes": 4, "estimated": True, "ingredients": [], "feeds": None}
    return client.post("/api/recipes", json={
        "title": "Pave", "servings": 4, "ingredients": parse_ingredients("2 lb potatoes"),
        "steps": [
            {**step, "id": "s1", "title": "Shingle", "text": "Shingle the potatoes in the pan.", "ingredients": ["i1"], "feeds": "s2"},
            {**step, "id": "s2", "title": "Repeat", "text": "Repeat until all are used.", "feeds": "s3"},
            {**step, "id": "s3", "title": "Bake", "text": "Bake for 90 minutes.", "kind": "oven", "minutes": 75, "estimated": False},
        ],
    }).json()  # fmt: skip


def test_the_text_can_be_put_back_together():
    items = parse_ingredients(INGREDIENTS)
    first = parse_steps(LINES, items)
    assert parse_steps(instructions_from(first, items), items) == first


def test_reading_again_joins_steps_and_keeps_set_times(client):
    recipe = old_recipe(client)
    steps = client.post(f"/api/recipes/{recipe['id']}/reread").json()["steps"]
    assert [(s["title"], s["minutes"]) for s in steps] == [("Shingle potatoes", 15), ("Bake", 75)]
    assert len(client.get("/api/recipes").json()[0]["steps"]) == 3  # nothing saved yet
    assert client.post("/api/recipes/99/reread").status_code == 404


def test_saving_the_new_steps_clears_notes_about_the_old_ones(client):
    recipe = old_recipe(client)
    here, other = f"{recipe['id']}.s2", "77.s2"
    items = [{"recipe_id": recipe["id"], "servings": 4, "early": {"s2": 10}}, {"recipe_id": 77, "servings": 4, "early": {"s2": 5}}]
    client.put("/api/meal", json={"serve_at": "2026-12-23T18:30", "items": items, "accepted": [f"hands:{here}:{other}", "hands:77.s1:77.s2"], "cook": {"done": [here, other]}})
    saved = client.post("/api/saved-meals", json={"name": "Sunday", "items": items}).json()

    client.put(f"/api/recipes/{recipe['id']}", json=recipe)  # an ordinary edit leaves them
    assert client.get("/api/meal").json()["items"] == items

    recipe["steps"] = client.post(f"/api/recipes/{recipe['id']}/reread").json()["steps"]
    client.put(f"/api/recipes/{recipe['id']}", json=recipe)
    meal = client.get("/api/meal").json()
    assert [i["early"] for i in meal["items"]] == [{}, {"s2": 5}]
    assert (meal["accepted"], meal["cook"]["done"]) == (["hands:77.s1:77.s2"], [other])
    with db.connect() as con:
        assert next(m for m in db._saved_meals(con) if m["id"] == saved["id"])["items"][0]["early"] == {}
