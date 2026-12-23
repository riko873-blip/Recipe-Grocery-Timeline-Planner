import sqlite3
import time

from fastapi.testclient import TestClient

from server import backup, db
from server.main import app


def test_copy_holds_the_data_and_old_ones_go(client, tmp_path):
    client.post("/api/groceries", json={"changes": [{"op": "add", "id": "x", "text": "Paper towels", "section": "Other"}]})
    where = tmp_path / "copies"
    where.mkdir()
    for day in range(1, 32):
        (where / f"meals-2020-01-{day:02}.db").touch()
    (where / "notes.txt").touch()
    copy = backup.make_copy(where)
    con = sqlite3.connect(copy)
    assert "Paper towels" in con.execute("SELECT body FROM groceries").fetchone()[0]
    con.close()
    assert len(backup.copies(where)) == backup.KEEP and copy in backup.copies(where)
    assert (where / "notes.txt").exists() and not list(where.glob("*.part"))


def test_app_backs_up_on_start_and_reports_a_stopped_backup(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "PATH", str(tmp_path / "meals.db"))
    where = tmp_path / "copies"
    where.mkdir()
    monkeypatch.setenv("MEAL_BACKUPS", str(where))
    with TestClient(app) as client:
        for _ in range(100):
            if backup.copies(where):
                break
            time.sleep(0.02)
        assert len(backup.copies(where)) == 1
        assert client.get("/api/health").status_code == 200
        monkeypatch.setattr(backup, "LATE", -1)
        assert client.get("/api/health").status_code == 503
