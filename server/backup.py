"""A daily copy of the database, made while the app runs. Set MEAL_BACKUPS to a folder to turn it on."""

import logging
import os
import sqlite3
import threading
import time
from datetime import date
from pathlib import Path

from . import db

KEEP = 30
LATE = 2 * 24 * 3600  # seconds without a new copy before the app reports itself unhealthy
CHECK_EVERY = 3600

log = logging.getLogger("uvicorn.error")
_started = time.time()


def folder() -> Path | None:
    name = os.environ.get("MEAL_BACKUPS")
    return Path(name) if name else None


def copies(where: Path) -> list[Path]:
    return sorted(where.glob("meals-????-??-??.db"))


def make_copy(where: Path) -> Path:
    """Copy the database safely while it's in use, check the copy, and drop the oldest ones."""
    copy = where / f"meals-{date.today()}.db"
    part = copy.with_suffix(".part")
    part.unlink(missing_ok=True)
    with db.connect():  # makes sure there is a database to copy
        pass
    source, target = sqlite3.connect(db.PATH, timeout=10), sqlite3.connect(part)
    try:
        source.backup(target)
        if target.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise sqlite3.DatabaseError("the copy is damaged")
    finally:
        target.close()
        source.close()
    part.chmod(0o600)  # it holds the hashed password too
    part.replace(copy)
    for old in copies(where)[:-KEEP]:
        old.unlink()
    return copy


def late(where: Path) -> bool:
    newest = max([_started, *(c.stat().st_mtime for c in copies(where))])
    return time.time() - newest > LATE


def _daily(where: Path, stop: threading.Event) -> None:
    while True:
        try:
            if not (where / f"meals-{date.today()}.db").exists():
                log.info("Backed up to %s", make_copy(where))
        except (OSError, sqlite3.Error) as problem:
            log.error("Backup failed: %s", problem)
        if stop.wait(CHECK_EVERY):
            return


def start() -> threading.Event:
    """Start the daily copies. Set the returned event to stop them."""
    stop = threading.Event()
    if where := folder():
        threading.Thread(target=_daily, args=(where, stop), daemon=True).start()
    return stop
