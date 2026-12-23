from concurrent.futures import ThreadPoolExecutor
from io import BytesIO

from pypdf import PdfReader

from server import db
from server.groceries import _latin


def change(client, *changes):
    reply = client.post("/api/groceries", json={"changes": changes})
    assert reply.status_code == 200, reply.text
    return reply.json()


def test_changes_are_stored_and_safe_to_resend(client):
    add = {"op": "add", "id": "x1", "text": "Paper towels", "section": "Other"}
    for _ in range(2):
        state = change(client, add, {"op": "tick", "key": "garlic", "bought": {"n:clove": 9}}, {"op": "done", "id": "x1", "on": True})
    assert state["extras"] == [{"id": "x1", "text": "Paper towels", "section": "Other", "done": True}]
    assert client.get("/api/state").json()["groceries"]["ticks"] == {"garlic": {"n:clove": 9}}
    state = change(client, {"op": "tick", "key": "garlic"}, {"op": "remove", "id": "x1"})
    assert (state["ticks"], state["extras"]) == ({}, [])


def test_an_item_without_an_amount_stays_ticked(client):
    assert change(client, {"op": "tick", "key": "salt", "bought": {}})["ticks"] == {"salt": {}}


def test_names_staples_sections_and_clearing(client):
    state = change(
        client,
        {"op": "same", "key": "scallion", "to": "green onion"}, {"op": "staple", "key": "rice", "on": True},
        {"op": "section", "key": "tofu", "section": "Frozen"}, {"op": "tick", "key": "tofu", "bought": {"g": 400}},
        {"op": "add", "id": "a", "text": "Soap", "section": "Other"}, {"op": "clear"},
    )  # fmt: skip
    assert state["same"] == {"scallion": "green onion"}
    assert (state["staples"], state["sections"], state["ticks"]) == ({"rice": True}, {"tofu": "Frozen"}, {})
    assert len(state["extras"]) == 1
    state = change(client, {"op": "split", "key": "scallion", "to": "green onion"})
    assert (state["same"], state["apart"]) == ({}, ["green onion|scallion"])


def test_two_phones_ticking_at_once_lose_nothing(client):
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda n: change(client, {"op": "tick", "key": f"item {n}", "bought": {}}), range(40)))
    assert len(client.get("/api/state").json()["groceries"]["ticks"]) == 40


def test_state_is_short_when_nothing_changed(client):
    first = client.get("/api/state").json()
    assert client.get(f"/api/state?since={first['version']}").json() == {"version": first["version"]}
    change(client, {"op": "staple", "key": "rice", "on": True})
    assert "recipes" in client.get(f"/api/state?since={first['version']}").json()


def test_unknown_changes_are_refused(client):
    assert client.post("/api/groceries", json={"changes": [{"op": "drop"}]}).status_code == 422


def test_pdf_has_every_item(client):
    lines = [{"text": f"1⅓ cups thing {n}", "note": "Roast chicken, Crème brûlée"} for n in range(80)]
    reply = client.post("/api/groceries/pdf", json={"title": "For Hummus & Pita", "groups": [{"name": "Produce", "lines": lines}]})
    assert reply.headers["content-type"] == "application/pdf"
    pages = PdfReader(BytesIO(reply.content)).pages
    text = "".join(p.extract_text() for p in pages)
    assert len(pages) > 1
    assert all(f"1 1/3 cups thing {n}\n" in text for n in range(80))


def test_pdf_text_without_special_fonts():
    assert _latin("2⅞ lb “jalapeño” – ⅓ cup 辣") == '2 7/8 lb "jalapeño" - 1/3 cup'


def test_deleting_and_putting_back_an_ingredient(client):
    # A list saved before deleting existed has no "gone" yet.
    with db.connect(write=True) as con:
        con.execute("INSERT INTO groceries (id, body) VALUES (1, '{\"ticks\": {}, \"extras\": []}')")
    assert change(client, {"op": "hide", "key": "garlic", "recipes": [1, 2]})["gone"] == {"garlic": [1, 2]}
    assert change(client, {"op": "hide", "key": "garlic", "recipes": None})["gone"] == {}
    change(client, {"op": "hide", "key": "garlic", "recipes": [1]})
    assert change(client, {"op": "clear"})["gone"] == {}
