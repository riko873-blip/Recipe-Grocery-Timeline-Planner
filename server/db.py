"""Recipes, the current meal, saved meals and the grocery list, kept in one SQLite file."""

import json
import os
import re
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
CREATE TABLE IF NOT EXISTS saved_meals (id INTEGER PRIMARY KEY, name TEXT NOT NULL, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS groceries (id INTEGER PRIMARY KEY, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS changes (id INTEGER PRIMARY KEY CHECK (id = 1), count INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS pictures (
  name TEXT PRIMARY KEY, data BLOB NOT NULL, added TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS login (id INTEGER PRIMARY KEY CHECK (id = 1), salt TEXT NOT NULL, hash TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, until INTEGER NOT NULL);
INSERT OR IGNORE INTO changes VALUES (1, 0);
"""
EXTRAS = ("image", "chef", "style")  # parts of a recipe that older ones may lack
EMPTY_COOK = {"done": [], "got": [], "held": {}}
EMPTY_MEAL = {"serve_at": None, "items": [], "accepted": [], "saved_id": None, "cook": EMPTY_COOK}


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
    extras = {name: recipe.get(name) for name in EXTRAS}
    with connect(write=True) as db:
        if None in extras.values() and recipe_id is not None:
            # This screen was opened before the recipe got these, so keep them.
            row = db.execute("SELECT body FROM recipes WHERE id = ?", (recipe_id,)).fetchone()
            old = json.loads(row["body"]) if row else {}
            extras = {name: old.get(name) if value is None else value for name, value in extras.items()}
        body = json.dumps({**body, **{name: value for name, value in extras.items() if value is not None}})
        if recipe_id is not None:
            _forget_old_steps(db, recipe_id, recipe["steps"])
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


def _forget_old_steps(db, recipe_id: int, steps: list[dict]) -> None:
    """When a recipe's steps were read again, their numbers mean other steps than before,
    so what the meals noted about the old ones no longer applies."""
    row = db.execute("SELECT body FROM recipes WHERE id = ?", (recipe_id,)).fetchone()
    old = json.loads(row["body"])["steps"] if row else []
    if not old or any(s.get("part") is not None for s in old) or all(s.get("part") is None for s in steps):
        return

    def tidy(meal: dict) -> dict:
        for item in meal["items"]:
            if item["recipe_id"] == recipe_id:
                item["early"] = {}
        meal["accepted"] = [a for a in meal["accepted"] if not re.search(rf":{recipe_id}\.", a)]
        if cook := meal.get("cook"):
            mine = f"{recipe_id}."
            cook["done"] = [k for k in cook["done"] if not k.startswith(mine)]
            cook["got"] = [k for k in cook["got"] if not k.startswith(mine)]
            cook["held"] = {k: v for k, v in cook["held"].items() if not k.startswith(mine)}
        return meal

    _store(db, "meals", tidy(_load(db, "meals", EMPTY_MEAL)))
    for saved in _saved_meals(db):
        body = tidy({"items": saved["items"], "accepted": saved["accepted"]})
        db.execute("UPDATE saved_meals SET body = ? WHERE id = ?", (json.dumps(body), saved["id"]))


def add_extras(recipe_id: int, found: dict) -> None:
    """Give a recipe the extras it has never had, leaving everything else in it alone."""
    with connect(write=True) as db:
        row = db.execute("SELECT body FROM recipes WHERE id = ?", (recipe_id,)).fetchone()
        if row:
            db.execute("UPDATE recipes SET body = ? WHERE id = ?", (json.dumps({**found, **json.loads(row["body"])}), recipe_id))


def _load(db, table: str, empty: dict) -> dict:
    row = db.execute(f"SELECT body FROM {table} WHERE id = 1").fetchone()
    return {**json.loads(json.dumps(empty)), **(json.loads(row["body"]) if row else {})}


def _store(db, table: str, body: dict) -> None:
    db.execute(f"INSERT OR REPLACE INTO {table} (id, body) VALUES (1, ?)", (json.dumps(body),))


def delete_recipe(recipe_id: int) -> bool:
    """Delete a recipe and take it out of the meal and the saved meals."""
    with connect(write=True) as db:
        gone = db.execute("DELETE FROM recipes WHERE id = ?", (recipe_id,)).rowcount > 0
        meal = _load(db, "meals", EMPTY_MEAL)
        meal["items"] = [i for i in meal["items"] if i["recipe_id"] != recipe_id]
        _store(db, "meals", meal)
        for saved in _saved_meals(db):
            items = [i for i in saved["items"] if i["recipe_id"] != recipe_id]
            if not items:
                db.execute("DELETE FROM saved_meals WHERE id = ?", (saved["id"],))
            elif len(items) < len(saved["items"]):
                body = json.dumps({"items": items, "accepted": saved["accepted"]})
                db.execute("UPDATE saved_meals SET body = ? WHERE id = ?", (body, saved["id"]))
        return gone


def get_meal() -> dict:
    with connect() as db:
        return _load(db, "meals", EMPTY_MEAL)


def save_meal(meal: dict) -> dict:
    with connect(write=True) as db:
        _store(db, "meals", meal)
    return meal


def change_cook(change: dict) -> dict:
    """Apply one change from the cooking view. Only what it names is touched, so two
    people cooking can both tick things off."""
    with connect(write=True) as db:
        meal = _load(db, "meals", EMPTY_MEAL)
        cook = meal["cook"]
        for name in ("done", "got"):
            cook[name] = [k for k in cook[name] if k not in change[name]] + [k for k, on in change[name].items() if on]
        for key, times in change["held"].items():
            if times:
                cook["held"][key] = times
            else:
                cook["held"].pop(key, None)
        meal["serve_at"] = change["serve_at"] or meal["serve_at"]
        _store(db, "meals", meal)
        return meal


def _saved_meal(row) -> dict:
    return {"id": row["id"], "name": row["name"], **json.loads(row["body"])}


def _saved_meals(db) -> list[dict]:
    return [_saved_meal(r) for r in db.execute("SELECT * FROM saved_meals ORDER BY name COLLATE NOCASE, id")]


def keep_meal(meal: dict, saved_id: int | None = None) -> dict | None:
    """Save a meal under a name, or replace the saved one with this id."""
    body = json.dumps({"items": meal["items"], "accepted": meal["accepted"]})
    with connect(write=True) as db:
        if saved_id is None:
            row = db.execute("INSERT INTO saved_meals (name, body) VALUES (?, ?) RETURNING *", (meal["name"], body)).fetchone()
        else:
            row = db.execute(
                "UPDATE saved_meals SET name = ?, body = ? WHERE id = ? RETURNING *", (meal["name"], body, saved_id)
            ).fetchone()
        return _saved_meal(row) if row else None


def delete_saved_meal(saved_id: int) -> bool:
    with connect(write=True) as db:
        return db.execute("DELETE FROM saved_meals WHERE id = ?", (saved_id,)).rowcount > 0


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
            "saved_meals": _saved_meals(db),
            "groceries": _load(db, "groceries", groceries.EMPTY),
        }
