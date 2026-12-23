import pytest
from fastapi.testclient import TestClient

from server import db, login
from server.main import app


@pytest.fixture
def stranger(tmp_path, monkeypatch):
    """A browser that hasn't signed in."""
    monkeypatch.setattr(db, "PATH", str(tmp_path / "meals.db"))
    monkeypatch.setattr(login, "_wrong", 0)
    monkeypatch.setattr(login, "_wait_until", 0.0)
    login.set_password("correct horse")
    return TestClient(app)


@pytest.fixture
def client(stranger):
    assert stranger.post("/api/login", json={"password": "correct horse"}).status_code == 204
    return stranger
