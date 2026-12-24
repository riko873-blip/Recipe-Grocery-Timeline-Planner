"""Recipe pictures: copied from the recipe's web page, shrunk, and kept in the database.

Keeping a copy means they still show when the site is down or moves the picture, and
the daily backup covers them.
"""

import hashlib
import json
import logging
import threading
from io import BytesIO

from . import db
from .links import LinkError, download, fetch, find_labels, find_picture

LONGEST = 1000  # pixels
MAX_PIXELS = 60_000_000
PATH = "/api/pictures/"

log = logging.getLogger("uvicorn.error")


def shrink(data: bytes) -> bytes:
    from PIL import Image, ImageOps  # slow to load, so only when needed

    try:
        with Image.open(BytesIO(data), formats=("JPEG", "PNG", "WEBP", "GIF", "AVIF")) as picture:
            if picture.width * picture.height > MAX_PIXELS:
                raise LinkError("That picture is too big to use.")
            picture.thumbnail((LONGEST, LONGEST))
            picture = ImageOps.exif_transpose(picture).convert("RGBA")
            paper = Image.new("RGB", picture.size, "white")
            paper.paste(picture, mask=picture)
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        raise LinkError("The recipe’s picture couldn’t be read.") from None
    result = BytesIO()
    paper.save(result, "JPEG", quality=82, optimize=True, progressive=True)
    return result.getvalue()


def keep(data: bytes) -> str:
    """Store a picture and return its address in the app."""
    name = f"{hashlib.sha256(data).hexdigest()[:32]}.jpg"
    with db.connect(write=True) as con:
        # Drop pictures no recipe uses, but leave time for a new recipe to be saved.
        con.execute(
            "DELETE FROM pictures WHERE added < datetime('now', '-2 days')"
            " AND NOT EXISTS (SELECT 1 FROM recipes WHERE instr(body, pictures.name))"
        )
        con.execute(
            "INSERT INTO pictures (name, data) VALUES (?, ?) ON CONFLICT (name) DO UPDATE SET added = datetime('now')",
            (name, data),
        )
    return PATH + name


def load(name: str) -> bytes | None:
    with db.connect() as con:
        row = con.execute("SELECT data FROM pictures WHERE name = ?", (name,)).fetchone()
    return row["data"] if row else None


def copy_from(address: str) -> str:
    """Keep the picture at this web address. No address means no picture, which is ""."""
    return keep(shrink(download(address))) if address else ""


def from_page(url: str) -> str:
    html, final = fetch(url)
    return copy_from(find_picture(html, final))


def fill_in() -> None:
    """Get pictures, chefs and styles for recipes saved before the app had them. Nothing else in the recipe changes."""
    with db.connect() as con:
        rows = [(r["id"], json.loads(r["body"])) for r in con.execute("SELECT id, body FROM recipes")]
    for recipe_id, body in rows:
        if not body.get("source") or all(name in body for name in db.EXTRAS):
            continue
        try:
            html, final = fetch(body["source"])
        except LinkError as problem:
            log.warning("Couldn't look up recipe %s yet: %s", recipe_id, problem)  # tried again at the next start
            continue
        found = find_labels(html, final)
        if "image" not in body:
            try:
                found["image"] = copy_from(find_picture(html, final))
            except LinkError as problem:
                log.warning("No picture for recipe %s yet: %s", recipe_id, problem)
        db.add_extras(recipe_id, found)


def start() -> None:
    threading.Thread(target=fill_in, daemon=True).start()
