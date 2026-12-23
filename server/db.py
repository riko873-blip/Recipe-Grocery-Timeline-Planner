"""Recipes and the current meal, kept in one SQLite file."""

import json
import os
import sqlite3
from contextlib import contextmanager

PATH = os.environ.get("MEAL_DB", "data/meals.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS recipes (
  id INTEGER PRIMARY KEY, title TEXT NOT NULL, servings REAL NOT NULL, body TEXT NOT NULL,
  updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS meals (id INTEGER PRIMARY KEY, body TEXT NOT NULL);
"""
EMPTY_MEAL = {"serve_at": None, "items": [], "accepted": []}


@contextmanager
def connect():
    os.makedirs(os.path.dirname(PATH) or ".", exist_ok=True)
    db = sqlite3.connect(PATH, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        db.executescript(SCHEMA)
        with db:
            yield db
    finally:
        db.close()


def _recipe(row) -> dict:
    return {"id": row["id"], "title": row["title"], "servings": row["servings"], **json.loads(row["body"])}


def list_recipes() -> list[dict]:
    with connect() as db:
        return [_recipe(r) for r in db.execute("SELECT * FROM recipes ORDER BY title COLLATE NOCASE")]


def save_recipe(recipe: dict, recipe_id: int | None = None) -> dict | None:
    body = json.dumps({"source": recipe["source"], "ingredients": recipe["ingredients"], "steps": recipe["steps"]})
    with connect() as db:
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


def _load_meal(db) -> dict:
    row = db.execute("SELECT body FROM meals WHERE id = 1").fetchone()
    return json.loads(row["body"]) if row else dict(EMPTY_MEAL)


def _store_meal(db, meal: dict) -> None:
    db.execute("INSERT OR REPLACE INTO meals (id, body) VALUES (1, ?)", (json.dumps(meal),))


def delete_recipe(recipe_id: int) -> bool:
    """Delete a recipe and take it out of the meal."""
    with connect() as db:
        gone = db.execute("DELETE FROM recipes WHERE id = ?", (recipe_id,)).rowcount > 0
        meal = _load_meal(db)
        meal["items"] = [i for i in meal["items"] if i["recipe_id"] != recipe_id]
        _store_meal(db, meal)
        return gone


def get_meal() -> dict:
    with connect() as db:
        return _load_meal(db)


def save_meal(meal: dict) -> dict:
    with connect() as db:
        _store_meal(db, meal)
    return meal
