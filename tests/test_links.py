import json
import socket

import httpx
import pytest

from server import links
from server.links import LinkError, fetch, find_labels, read_page

URL = "https://example.com/beans"
RECIPE = {
    "@context": "https://schema.org", "@type": "Recipe", "name": "Beans &amp; butter", "recipeYield": "6 servings",
    "recipeIngredient": ["1 lb green beans", "2 tbsp butter"],
    "recipeInstructions": [
        {"@type": "HowToStep", "text": "Boil the beans for 4 minutes."},
        {"@type": "HowToStep", "text": "Toss with the butter."},
    ],
}  # fmt: skip


def page(**changes):
    data = {k: v for k, v in {**RECIPE, **changes}.items() if v is not None}
    return f'<html><head><script type="application/ld+json">{json.dumps(data)}</script></head><body></body></html>'


@pytest.fixture(autouse=True)
def public_names(monkeypatch):
    """Look names up without the network."""
    monkeypatch.delenv("HTTPS_PROXY", raising=False)
    monkeypatch.delenv("https_proxy", raising=False)
    known = {"example.com": "93.184.215.14", "router.example.com": "192.168.1.1"}

    def lookup(host, port, **_):
        if host not in known:
            raise socket.gaierror
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (known[host], port))]

    monkeypatch.setattr(links.socket, "getaddrinfo", lookup)


def site(status=200, text="", headers=None):
    return httpx.MockTransport(lambda _: httpx.Response(status, html=text, headers=headers))


def test_reads_a_recipe_page():
    found = read_page(page(), URL)
    assert found == {
        "title": "Beans & butter", "servings": 6, "source": URL,
        "ingredients": "1 lb green beans\n2 tbsp butter",
        "instructions": "Boil the beans for 4 minutes.\nToss with the butter.",
    }  # fmt: skip


@pytest.mark.parametrize("given, chef, style", [
    ({"author": {"@type": "Person", "name": "Ina &amp; Jeffrey"}, "recipeCuisine": "Greek,Turkish, Greek"}, "Ina & Jeffrey", "Greek, Turkish"),
    ({"author": "https://example.com/ina"}, "", ""),
    ({}, "", ""),
])  # fmt: skip
def test_finds_the_chef_and_style(given, chef, style):
    assert find_labels(page(**given), URL) == {"chef": chef, "style": style}
    assert find_labels("<p>Hello</p>", URL) == {"chef": "", "style": ""}


def test_missing_parts_are_left_blank():
    found = read_page(page(recipeYield=None, recipeInstructions=None), URL)
    assert found["servings"] is None
    assert found["instructions"] == ""
    assert found["ingredients"]


def test_a_page_without_a_recipe():
    with pytest.raises(LinkError, match="No recipe found"):
        read_page("<html><body>Hello</body></html>", URL)


@pytest.mark.parametrize("url", [
    "http://192.168.1.20:9925", "http://127.0.0.1/", "http://[::1]/", "http://169.254.169.254/", "http://100.100.1.2/",
    "https://router.example.com/",
])  # fmt: skip
def test_home_network_is_off_limits(url):
    with pytest.raises(LinkError, match="your own network"):
        fetch(url, site())


def test_forwarding_to_the_home_network_is_refused():
    with pytest.raises(LinkError, match="your own network"):
        fetch(URL, site(302, headers={"location": "http://192.168.1.1/"}))


@pytest.mark.parametrize("url", ["file:///etc/passwd", "ftp://example.com/", "https://", "http://[bad"])
def test_not_a_web_link(url):
    with pytest.raises(LinkError, match="web link"):
        fetch(url, site())


@pytest.mark.parametrize("status, words", [(403, "doesn’t let apps"), (404, "doesn’t exist"), (500, r"error \(500\)")])
def test_site_problems_are_explained(status, words):
    with pytest.raises(LinkError, match=words):
        fetch(URL, site(status))


def test_other_failures_are_explained():
    with pytest.raises(LinkError, match="no site at"):
        fetch("https://exmaple.test/", site())
    with pytest.raises(LinkError, match="too big"):
        fetch(URL, site(text="x" * (links.MAX_BYTES + 1)))
    with pytest.raises(LinkError, match="keeps forwarding"):
        fetch(URL, site(302, headers={"location": URL}))

    def slow(request):
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(LinkError, match="too long"):
        fetch(URL, httpx.MockTransport(slow))


def test_api_explains_a_bad_link(client):
    reply = client.post("/api/import", json={"url": "http://192.168.1.1/"})
    assert reply.status_code == 422
    assert "your own network" in reply.json()["detail"]
