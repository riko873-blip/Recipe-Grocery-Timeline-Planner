import pytest

from tests.test_api import recipe


@pytest.fixture
def beans(client):
    return client.post("/api/recipes", json=recipe(client)).json()["id"]


def saved(client):
    return client.get("/api/state").json()["saved_meals"]


def test_save_change_and_delete(client, beans):
    meal = {"name": "  Bean night ", "items": [{"recipe_id": beans, "servings": 2, "early": {"s1": 30}}]}
    kept = client.post("/api/saved-meals", json=meal).json()
    assert kept["name"] == "Bean night"
    assert saved(client) == [kept]
    assert client.put(f"/api/saved-meals/{kept['id']}", json={**meal, "name": "Beans again"}).json()["name"] == "Beans again"
    assert client.delete(f"/api/saved-meals/{kept['id']}").status_code == 204
    assert client.delete(f"/api/saved-meals/{kept['id']}").status_code == 404
    assert client.put(f"/api/saved-meals/{kept['id']}", json=meal).status_code == 404
    assert client.post("/api/saved-meals", json={"name": "Empty", "items": []}).status_code == 422


def test_deleting_a_recipe_takes_it_out_of_saved_meals(client, beans):
    other = client.post("/api/recipes", json=recipe(client)).json()["id"]
    both = [{"recipe_id": beans, "servings": 2}, {"recipe_id": other, "servings": 2}]
    client.post("/api/saved-meals", json={"name": "Both", "items": both})
    client.post("/api/saved-meals", json={"name": "Just beans", "items": both[:1]})
    client.delete(f"/api/recipes/{beans}")
    assert [(m["name"], [i["recipe_id"] for i in m["items"]]) for m in saved(client)] == [("Both", [other])]


def test_two_people_cooking_keep_each_others_ticks(client, beans):
    client.put("/api/meal", json={"serve_at": "2026-12-23T18:30", "items": [{"recipe_id": beans, "servings": 2}]})
    client.post("/api/meal/cook", json={"done": {"1.s1": True}, "got": {"1.s1.i1": True}})
    client.post("/api/meal/cook", json={"done": {"1.s2": True}, "held": {"1.s2": {"start": "2026-12-23T18:20"}}, "serve_at": "2026-12-23T18:40"})
    meal = client.get("/api/meal").json()
    assert meal["cook"] == {"done": ["1.s1", "1.s2"], "got": ["1.s1.i1"], "held": {"1.s2": {"start": "2026-12-23T18:20", "end": None}}}
    assert meal["serve_at"] == "2026-12-23T18:40"
    client.post("/api/meal/cook", json={"done": {"1.s1": False}, "held": {"1.s2": None}})
    meal = client.get("/api/meal").json()
    assert (meal["cook"]["done"], meal["cook"]["held"], meal["serve_at"]) == (["1.s2"], {}, "2026-12-23T18:40")
    assert client.post("/api/meal/cook", json={"serve_at": "soon"}).status_code == 422
