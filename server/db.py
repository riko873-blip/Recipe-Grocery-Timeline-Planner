"""Recipes, the current meal and the grocery list, kept in one SQLite file."""

import json
import os
import sqlite3
from contextlib import contextmanager

from . import groceries

PATH = os.environ.get("MEAL_DB", "data/meals.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS recipes (
  id INTEGER PRIMARY KEY, title TEXT NOT NULL, servings REAL NOT NULL, body TEXT NOT NULL,
  updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS meals (id INTEGER PRIMARY KEY, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS groceries (id INTEGER PRIMARY KEY, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS changes (id INTEGER PRIMARY KEY CHECK (id = 1), count INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS pictures (
  name TEXT PRIMARY KEY, data BLOB NOT NULL, added TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS login (id INTEGER PRIMARY KEY CHECK (id = 1), salt TEXT NOT NULL, hash TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, until INTEGER NOT NULL);
INSERT OR IGNORE INTO changes VALUES (1, 0);
"""
EMPTY_MEAL = {"serve_at": None, "items": [], "accepted": []}


@contextmanager
def connect(write: bool = False):
    """Open the database. `write` locks it first, so two phones can't overwrite each
    other's change, and counts the change so other screens know to refresh."""
    os.makedirs(os.path.dirname(PATH) or ".", exist_ok=True)
    db = sqlite3.connect(PATH, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        db.executescript(SCHEMA)
        with db:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db
            if write:
                db.execute("UPDATE changes SET count = count + 1")
    finally:
        db.close()


def _recipe(row) -> dict:
    return {"id": row["id"], "title": row["title"], "servings": row["servings"], **json.loads(row["body"])}


def _recipes(db) -> list[dict]:
    return [_recipe(r) for r in db.execute("SELECT * FROM recipes ORDER BY title COLLATE NOCASE")]


def list_recipes() -> list[dict]:
    with connect() as db:
        return _recipes(db)


def save_recipe(recipe: dict, recipe_id: int | None = None) -> dict | None:
    body = {"source": recipe["source"], "ingredients": recipe["ingredients"], "steps": recipe["steps"]}
    image = recipe.get("image")
    with connect(write=True) as db:
        if image is None and recipe_id is not None:
            # This screen was opened before the recipe got its picture, so keep that.
            old = db.execute("SELECT body FROM recipes WHERE id = ?", (recipe_id,)).fetchone()
            image = json.loads(old["body"]).get("image") if old else None
        if image is not None:
            body["image"] = image
        body = json.dumps(body)
        if recipe_id is None:
            row = db.execute(
                "INSERT INTO recipes (title, servings, body) VALUES (?, ?, ?) RETURNING *",
                (recipe["title"], recipe["servings"], body),
            ).fetchone()
        else:
            row = db.execute(
                "UPDATE recipes SET title = ?, servings = ?, body = ?, updated_at = datetime('now')"
                " WHERE id = ? RETURNING *",
                (recipe["title"], recipe["servings"], body, recipe_id),
            ).fetchone()
        return _recipe(row) if row else None


def set_image(recipe_id: int, image: str) -> None:
    """Give a recipe its first picture, leaving everything else in it alone."""
    with connect(write=True) as db:
        row = db.execute("SELECT body FROM recipes WHERE id = ?", (recipe_id,)).fetchone()
        body = json.loads(row["body"]) if row else {"image": ""}
        if "image" not in body:
            db.execute("UPDATE recipes SET body = ? WHERE id = ?", (json.dumps({**body, "image": image}), recipe_id))


def _load(db, table: str, empty: dict) -> dict:
    row = db.execute(f"SELECT body FROM {table} WHERE id = 1").fetchone()
    return {**json.loads(json.dumps(empty)), **(json.loads(row["body"]) if row else {})}


def _store(db, table: str, body: dict) -> None:
    db.execute(f"INSERT OR REPLACE INTO {table} (id, body) VALUES (1, ?)", (json.dumps(body),))


def delete_recipe(recipe_id: int) -> bool:
    """Delete a recipe and take it out of the meal."""
    with connect(write=True) as db:
        gone = db.execute("DELETE FROM recipes WHERE id = ?", (recipe_id,)).rowcount > 0
        meal = _load(db, "meals", EMPTY_MEAL)
        meal["items"] = [i for i in meal["items"] if i["recipe_id"] != recipe_id]
        _store(db, "meals", meal)
        return gone


def get_meal() -> dict:
    with connect() as db:
        return _load(db, "meals", EMPTY_MEAL)


def save_meal(meal: dict) -> dict:
    with connect(write=True) as db:
        _store(db, "meals", meal)
    return meal


def change_groceries(changes: list[dict]) -> dict:
    with connect(write=True) as db:
        state = _load(db, "groceries", groceries.EMPTY)
        for change in changes:
            groceries.apply(state, change)
        _store(db, "groceries", state)
        return state


def everything(since: int | None = None) -> dict:
    """All data, or just the change count when nothing changed since the caller last asked."""
    with connect() as db:
        count = db.execute("SELECT count FROM changes").fetchone()["count"]
        if count == since:
            return {"version": count}
        return {
            "version": count,
            "recipes": _recipes(db),
            "meal": _load(db, "meals", EMPTY_MEAL),
            "groceries": _load(db, "groceries", groceries.EMPTY),
        }
