import sqlite3

import pytest
from fastapi.testclient import TestClient

from server import db, login
from server.main import OPEN, app


def test_everything_but_login_and_health_needs_the_password(stranger):
    checked = 0
    for route in app.routes:
        path = getattr(route, "path", "")
        if not path.startswith("/api") or path in OPEN:
            continue
        for method in route.methods - {"HEAD"}:
            assert stranger.request(method, path.replace("{recipe_id}", "1")).status_code == 401, path
            checked += 1
    assert checked >= 10
    for path in ("/docs", "/openapi.json"):
        assert "openapi" not in stranger.get(path).text


def test_sign_in_and_out(stranger):
    assert stranger.post("/api/login", json={"password": "wrong"}).status_code == 403
    reply = stranger.post("/api/login", json={"password": "correct horse"})
    cookie = reply.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    assert stranger.get("/api/state").status_code == 200
    token = stranger.cookies[login.COOKIE]
    stranger.post("/api/logout")
    assert stranger.get("/api/state", headers={"Cookie": f"{login.COOKIE}={token}"}).status_code == 401


def test_neither_password_nor_token_is_stored(client):
    client.get("/api/state")
    con = sqlite3.connect(db.PATH)
    dump = "\n".join(con.iterdump())
    con.close()
    assert "correct horse" not in dump and client.cookies[login.COOKIE] not in dump


def test_wrong_guesses_have_to_wait(client, monkeypatch):
    other = TestClient(app)
    for _ in range(login.TRIES):
        assert other.post("/api/login", json={"password": "guess"}).status_code == 403
    assert other.post("/api/login", json={"password": "correct horse"}).status_code == 429
    assert client.get("/api/state").status_code == 200  # signed-in phones carry on
    monkeypatch.setattr(login, "_wait_until", 0.0)
    assert other.post("/api/login", json={"password": "correct horse"}).status_code == 204


def test_new_password_signs_everyone_out(client):
    login.set_password("another one")
    assert client.get("/api/state").status_code == 401
    with pytest.raises(ValueError):
        login.set_password("short")


def test_no_password_means_no_entry(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "PATH", str(tmp_path / "new.db"))
    monkeypatch.setattr(login, "_wait_until", 0.0)
    fresh = TestClient(app)
    assert fresh.get("/api/state").status_code == 401
    assert fresh.post("/api/login", json={"password": ""}).status_code == 409
