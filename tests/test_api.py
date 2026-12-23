from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from server import db
from server.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "PATH", str(tmp_path / "meals.db"))
    return TestClient(app)


def recipe(client):
    parsed = client.post("/api/parse", json={"ingredients": "1 lb beans", "instructions": "Boil the beans for 4 minutes.\nToss."}).json()
    return {"title": "Beans", "servings": 4, **parsed}


def test_paste_save_edit_and_delete(client):
    saved = client.post("/api/recipes", json=recipe(client))
    assert saved.status_code == 201
    body = saved.json()
    body["steps"][0]["minutes"] = 6
    assert client.put(f"/api/recipes/{body['id']}", json=body).json()["steps"][0]["minutes"] == 6
    meal = {"serve_at": "2026-12-23T18:30", "items": [{"recipe_id": body["id"], "servings": 2}], "accepted": []}
    client.put("/api/meal", json=meal)
    assert client.get("/api/meal").json()["items"][0]["servings"] == 2
    assert client.delete(f"/api/recipes/{body['id']}").status_code == 204
    assert client.get("/api/recipes").json() == []
    assert client.get("/api/meal").json()["items"] == []


def test_steps_that_loop_are_refused(client):
    bad = recipe(client)
    bad["steps"][1]["feeds"] = bad["steps"][0]["id"]
    reply = client.post("/api/recipes", json=bad)
    assert reply.status_code == 422
    assert "must lead to a later step" in reply.text


def test_missing_recipe(client):
    assert client.put("/api/recipes/99", json=recipe(client)).status_code == 404
    assert client.delete("/api/recipes/99").status_code == 404


def test_first_requests_on_a_new_database_can_overlap(tmp_path, monkeypatch):
    for n in range(20):
        monkeypatch.setattr(db, "PATH", str(tmp_path / f"{n}.db"))
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(lambda _: (db.list_recipes(), db.get_meal(), db.save_meal(db.EMPTY_MEAL)), range(8)))
