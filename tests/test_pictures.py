import json
from io import BytesIO

import pytest
from PIL import Image

from server import db, links, pictures
from server.links import LinkError, find_picture

URL = "https://example.com/recipes/beans"
STEP = {"id": "s1", "title": "Boil", "kind": "hands", "minutes": 4}
RECIPE = {"title": "Beans", "servings": 4, "source": URL, "ingredients": [], "steps": [STEP]}


def photo(size=(3000, 2000), kind="PNG", mode="RGB"):
    data = BytesIO()
    Image.new(mode, size, "green").save(data, kind)
    return data.getvalue()


@pytest.fixture
def web(monkeypatch):
    """A recipe site with one page and one picture."""
    site = {"html": '<meta property="og:image" content="/beans.png">', "photo": photo()}

    def fetch(url, transport=None):
        if site["html"] is None:
            raise LinkError("Couldn’t connect to that site.")
        return site["html"], url

    monkeypatch.setattr(pictures, "fetch", fetch)
    monkeypatch.setattr(links, "fetch", fetch)
    monkeypatch.setattr(pictures, "download", lambda url: site["photo"])
    return site


def test_finds_the_recipes_picture():
    data = {"@context": "https://schema.org", "@type": "Recipe", "name": "Beans", "image": ["https://cdn.example.com/a.jpg"]}
    assert find_picture(f'<script type="application/ld+json">{json.dumps(data)}</script>', URL) == "https://cdn.example.com/a.jpg"
    assert find_picture('<meta property="og:image" content="/beans.png">', URL) == "https://example.com/beans.png"
    assert find_picture("<p>Hello</p>", URL) == ""


@pytest.mark.parametrize("data", [photo(), photo(kind="WEBP", mode="RGBA"), photo((800, 3000), "GIF")])
def test_pictures_are_shrunk_to_jpeg(data):
    with Image.open(BytesIO(pictures.shrink(data))) as small:
        assert small.format == "JPEG" and max(small.size) == 1000


def test_junk_is_refused():
    with pytest.raises(LinkError):
        pictures.shrink(b"<svg onload=alert(1)>")


def test_picture_is_served_and_kept_until_removed(client, web):
    image = client.post("/api/picture", json={"url": URL}).json()["image"]
    reply = client.get(image)
    assert reply.headers["content-type"] == "image/jpeg" and "immutable" in reply.headers["cache-control"]
    saved = client.post("/api/recipes", json={**RECIPE, "image": image}).json()
    assert saved["image"] == image
    # A screen opened before the picture arrived doesn't know about it.
    old = {k: v for k, v in saved.items() if k != "image"}
    assert client.put(f"/api/recipes/{saved['id']}", json=old).json()["image"] == image
    assert client.put(f"/api/recipes/{saved['id']}", json={**saved, "image": ""}).json()["image"] == ""
    assert client.post("/api/recipes", json={**RECIPE, "image": "https://evil.example/x.jpg"}).status_code == 422


def test_earlier_recipes_get_what_they_lack_and_keep_their_edits(client, web):
    edited = {**RECIPE, "title": "Our beans", "steps": [{**STEP, "minutes": 9}]}
    saved = client.post("/api/recipes", json=edited).json()
    pasted = client.post("/api/recipes", json={**RECIPE, "title": "Pasted", "source": ""}).json()
    html = web["html"] + (
        '<script type="application/ld+json">{"@context":"https://schema.org","@type":"Recipe","name":"Beans",'
        '"author":{"@type":"Person","name":"Ina"},"recipeCuisine":["Greek","Turkish"]}</script>'
    )
    web["html"] = None
    pictures.fill_in()  # the site is down: try again next time
    assert "image" not in client.get("/api/recipes").json()[0]
    web["html"] = html
    pictures.fill_in()
    after = {r["id"]: r for r in client.get("/api/recipes").json()}
    assert client.get(after[saved["id"]].pop("image")).status_code == 200
    assert (after[saved["id"]].pop("chef"), after[saved["id"]].pop("style")) == ("Ina", "Greek, Turkish")
    assert after == {saved["id"]: saved, pasted["id"]: pasted}
    client.put(f"/api/recipes/{saved['id']}", json={**saved, "image": "", "chef": "Our Ina"})
    pictures.fill_in()  # a removed picture stays removed, and so does a changed chef
    after = {r["id"]: r for r in client.get("/api/recipes").json()}[saved["id"]]
    assert (after["image"], after["chef"], after["style"]) == ("", "Our Ina", "Greek, Turkish")


def test_unused_pictures_are_dropped_after_a_while(client):
    unused, used = pictures.keep(b"unused"), pictures.keep(b"used")
    client.post("/api/recipes", json={**RECIPE, "image": used})
    with db.connect(write=True) as con:
        con.execute("UPDATE pictures SET added = '2020-01-01'")
    pictures.keep(b"new")
    assert (client.get(unused).status_code, client.get(used).status_code) == (404, 200)


def test_a_missing_picture_doesnt_stop_the_recipe(client, web, monkeypatch):
    web["html"] = (
        '<script type="application/ld+json">{"@context":"https://schema.org","@type":"Recipe","name":"Beans",'
        '"image":"https://example.com/a.jpg","recipeIngredient":["1 lb beans"],"recipeInstructions":"Boil."}</script>'
    )
    web["photo"] = b"not a picture"
    found = client.post("/api/import", json={"url": URL}).json()
    assert (found["title"], found["image"]) == ("Beans", None) and "picture" not in found
