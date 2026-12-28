"""Web API, plus the built web app."""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from fastapi.concurrency import run_in_threadpool
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints, model_validator

from . import backup, db, groceries, login, pictures
from .ingredients import parse_ingredients, parse_line
from .links import LinkError, fetch, import_link, read_page
from .steps import instructions_from, keep_times, parse_steps


@asynccontextmanager
async def running(_app):
    stop = backup.start()
    pictures.start()
    yield
    stop.set()


app = FastAPI(title="Meal timeline", lifespan=running, docs_url=None, redoc_url=None, openapi_url=None)
OPEN = {"/api/login", "/api/health"}  # everything else under /api needs the password


@app.middleware("http")
async def guard(request: Request, call_next):
    path = request.scope["path"]
    if path.startswith("/api") and path not in OPEN:
        if not await run_in_threadpool(login.signed_in, request.cookies.get(login.COOKIE)):
            return JSONResponse({"detail": "Sign in first."}, 401)
    response = await call_next(request)
    if not path.startswith("/assets/"):
        # Phones must ask for the page again, or they'd keep an old one after an update.
        response.headers.setdefault("Cache-Control", "no-cache")
    return response


class Amount(BaseModel):
    qty: float = Field(ge=0)
    max: float | None = None
    unit: str = ""


class Ingredient(BaseModel):
    id: str
    raw: str
    name: str
    names: list[str] = []
    amounts: list[Amount] = []
    size: str = ""
    prep: str = ""
    section: str = ""


class Step(BaseModel):
    id: str
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    # Which part of the recipe ("Pita"), or "". None marks steps read before the app told parts apart.
    part: str | None = Field(default=None, max_length=80)
    text: str = ""
    kind: Literal["hands", "oven", "wait"]
    minutes: int = Field(ge=1, le=10080)
    estimated: bool = False
    temp: int | None = None
    preheat: bool = False
    ingredients: list[str] = []
    feeds: str | None = None


Label = Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)]


class Recipe(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    servings: float = Field(gt=0, le=500)
    source: str = Field(default="", max_length=2000, pattern=r"^(https?://.*)?$")
    ingredients: list[Ingredient]
    steps: list[Step] = Field(min_length=1)
    # "" is no picture. None is not known, so a saved one is left alone.
    image: str | None = Field(default=None, pattern=r"^(/api/pictures/[0-9a-f]{32}\.jpg)?$")
    # The same goes for these two. A style can be several, with commas between.
    chef: Label | None = None
    style: Label | None = None

    @model_validator(mode="after")
    def steps_run_forward(self):
        """A step may only feed a later one, so the chart can never loop."""
        order = {s.id: n for n, s in enumerate(self.steps)}
        if len(order) != len(self.steps):
            raise ValueError("two steps share an id")
        for step in self.steps:
            if step.feeds is not None and order.get(step.feeds, -1) <= order[step.id]:
                raise ValueError(f"step “{step.title}” must lead to a later step")
        return self


class MealItem(BaseModel):
    recipe_id: int
    servings: float = Field(gt=0, le=500)
    early: dict[str, int] = {}


LocalTime = Annotated[str, StringConstraints(pattern=r"^\d{4}-\d\d-\d\dT\d\d:\d\d$")]
Key = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Text = Annotated[str, StringConstraints(max_length=1000)]


class Held(BaseModel):
    """When a step really started, and when it ends if that can't move."""

    start: LocalTime
    end: LocalTime | None = None


class Cook(BaseModel):
    """How far the cooking has got: finished steps, ingredients in hand, and steps whose times are fixed."""

    done: list[Key] = Field(default=[], max_length=2000)
    got: list[Key] = Field(default=[], max_length=5000)
    held: dict[Key, Held] = {}


class CookChange(BaseModel):
    done: dict[Key, bool] = {}
    got: dict[Key, bool] = {}
    held: dict[Key, Held | None] = {}
    serve_at: LocalTime | None = None


class Meal(BaseModel):
    serve_at: LocalTime | None = None
    items: list[MealItem] = []
    accepted: list[str] = []
    saved_id: int | None = None  # the saved meal this one came from
    cook: Cook = Cook()


class SavedMeal(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    items: list[MealItem] = Field(min_length=1, max_length=100)
    accepted: list[str] = []


class TickChange(BaseModel):
    op: Literal["tick"]
    key: Key
    bought: dict[str, float] | None = None


class AddChange(BaseModel):
    op: Literal["add"]
    id: Key
    text: Key
    section: Key


class DoneChange(BaseModel):
    op: Literal["done"]
    id: Key
    on: bool


class RemoveChange(BaseModel):
    op: Literal["remove"]
    id: Key


class HideChange(BaseModel):
    op: Literal["hide"]
    key: Key
    recipes: Annotated[list[int], Field(max_length=500)] | None = None


class StapleChange(BaseModel):
    op: Literal["staple"]
    key: Key
    on: bool


class SectionChange(BaseModel):
    op: Literal["section"]
    key: Key
    section: Key


class NameChange(BaseModel):
    op: Literal["same", "split"]
    key: Key
    to: Key


class ClearChange(BaseModel):
    op: Literal["clear"]


Change = Annotated[
    TickChange | AddChange | DoneChange | RemoveChange | HideChange | StapleChange | SectionChange | NameChange | ClearChange,
    Field(discriminator="op"),
]


class Changes(BaseModel):
    changes: list[Change] = Field(max_length=2000)


class PrintLine(BaseModel):
    text: Text
    note: Text = ""


class PrintGroup(BaseModel):
    name: Text
    lines: list[PrintLine] = Field(max_length=1000)


class PrintList(BaseModel):
    title: Text = ""
    groups: list[PrintGroup] = Field(max_length=50)


class Pasted(BaseModel):
    ingredients: str = Field(default="", max_length=50_000)
    instructions: str = Field(default="", max_length=100_000)


class Link(BaseModel):
    url: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class Line(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class Password(BaseModel):
    password: str = Field(max_length=200)


@app.post("/api/login", status_code=204)
def sign_in(given: Password, response: Response) -> None:
    try:
        token = login.sign_in(given.password)
    except login.LoginError as problem:
        raise HTTPException(problem.status, str(problem)) from None
    # Not marked "secure", because the app is opened over plain http at home.
    response.set_cookie(login.COOKIE, token, max_age=login.STAYS, httponly=True, samesite="strict")


@app.post("/api/logout", status_code=204)
def sign_out(request: Request, response: Response) -> None:
    login.sign_out(request.cookies[login.COOKIE])
    response.delete_cookie(login.COOKIE, httponly=True, samesite="strict")


@app.get("/api/health")
def health() -> dict:
    with db.connect():
        pass
    where = backup.folder()
    if where and backup.late(where):
        raise HTTPException(503, "The daily backup has stopped working")
    return {"ok": True}


@app.post("/api/parse")
def parse(pasted: Pasted) -> dict:
    ingredients = parse_ingredients(pasted.ingredients)
    return {"ingredients": ingredients, "steps": parse_steps(pasted.instructions, ingredients)}


@app.post("/api/import")
def import_recipe(link: Link) -> dict:
    try:
        found = import_link(link.url)
    except LinkError as problem:
        raise HTTPException(422, str(problem)) from None
    try:
        found["image"] = pictures.copy_from(found.pop("picture"))
    except LinkError:
        found["image"] = None  # the recipe matters more than its picture
    return found


@app.post("/api/picture")
def get_picture(link: Link) -> dict:
    """The picture on a recipe's page."""
    try:
        image = pictures.from_page(link.url)
    except LinkError as problem:
        raise HTTPException(422, f"Couldn’t get the picture. {str(problem).split(' Copy its')[0].split(', or: ')[0]}") from None
    if not image:
        raise HTTPException(422, "That page doesn’t name a picture for its recipe.")
    return {"image": image}


@app.get("/api/pictures/{name}")
def picture(name: str) -> Response:
    data = pictures.load(name)
    if not data:
        raise HTTPException(404, "That picture isn’t here any more")
    # The name comes from the contents, so a picture never changes.
    return Response(data, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=31536000, immutable"})


@app.post("/api/parse-line")
def parse_one(line: Line) -> dict:
    return parse_line(line.text)


@app.get("/api/recipes")
def recipes() -> list[dict]:
    return db.list_recipes()


@app.post("/api/recipes", status_code=201)
def add_recipe(recipe: Recipe) -> dict:
    return db.save_recipe(recipe.model_dump())


@app.put("/api/recipes/{recipe_id}")
def update_recipe(recipe_id: int, recipe: Recipe) -> dict:
    saved = db.save_recipe(recipe.model_dump(), recipe_id)
    if not saved:
        raise HTTPException(404, "That recipe was deleted")
    return saved


@app.post("/api/recipes/{recipe_id}/reread")
def reread(recipe_id: int) -> dict:
    """The recipe's steps, read again. Nothing is saved until the person has checked them."""
    recipe = next((r for r in db.list_recipes() if r["id"] == recipe_id), None)
    if not recipe:
        raise HTTPException(404, "That recipe was deleted")
    text = ""
    if recipe.get("source"):
        try:
            text = read_page(*fetch(recipe["source"]))["instructions"]
        except LinkError:
            pass  # the saved steps hold nearly everything the page said
    text = text or instructions_from(recipe["steps"], recipe["ingredients"])
    steps = parse_steps(text, recipe["ingredients"])
    if not steps:
        raise HTTPException(422, "Couldn’t find any steps to read again.")
    keep_times(steps, recipe["steps"])
    return {"steps": steps}


@app.delete("/api/recipes/{recipe_id}", status_code=204)
def remove_recipe(recipe_id: int) -> None:
    if not db.delete_recipe(recipe_id):
        raise HTTPException(404, "That recipe was already deleted")


@app.get("/api/meal")
def meal() -> dict:
    return db.get_meal()


@app.put("/api/meal")
def update_meal(new: Meal) -> dict:
    return db.save_meal(new.model_dump())


@app.post("/api/meal/cook")
def cook_meal(change: CookChange) -> dict:
    return db.change_cook(change.model_dump())


@app.post("/api/saved-meals", status_code=201)
def add_saved_meal(meal: SavedMeal) -> dict:
    return db.keep_meal(meal.model_dump())


@app.put("/api/saved-meals/{saved_id}")
def update_saved_meal(saved_id: int, meal: SavedMeal) -> dict:
    saved = db.keep_meal(meal.model_dump(), saved_id)
    if not saved:
        raise HTTPException(404, "That saved meal was deleted")
    return saved


@app.delete("/api/saved-meals/{saved_id}", status_code=204)
def remove_saved_meal(saved_id: int) -> None:
    if not db.delete_saved_meal(saved_id):
        raise HTTPException(404, "That saved meal was already deleted")


@app.get("/api/state")
def state(since: int | None = None) -> dict:
    """Asked every few seconds by open screens, so it stays small when nothing changed."""
    return db.everything(since)


@app.post("/api/groceries")
def change_groceries(new: Changes) -> dict:
    return db.change_groceries([c.model_dump() for c in new.changes])


@app.post("/api/groceries/pdf")
def groceries_pdf(printed: PrintList) -> Response:
    pdf = groceries.make_pdf(printed.title, [g.model_dump() for g in printed.groups])
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": 'inline; filename="groceries.pdf"'})


WEB = Path(__file__).parent.parent / "web" / "dist"
if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True))
