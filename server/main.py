"""Web API, plus the built web app."""

from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints, model_validator

from . import db, groceries
from .ingredients import parse_ingredients, parse_line
from .links import LinkError, import_link
from .steps import parse_steps

app = FastAPI(title="Meal timeline")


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
    text: str = ""
    kind: Literal["hands", "oven", "wait"]
    minutes: int = Field(ge=1, le=10080)
    estimated: bool = False
    temp: int | None = None
    preheat: bool = False
    ingredients: list[str] = []
    feeds: str | None = None


class Recipe(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    servings: float = Field(gt=0, le=500)
    source: str = Field(default="", max_length=2000, pattern=r"^(https?://.*)?$")
    ingredients: list[Ingredient]
    steps: list[Step] = Field(min_length=1)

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


class Meal(BaseModel):
    serve_at: str | None = Field(default=None, pattern=r"^\d{4}-\d\d-\d\dT\d\d:\d\d$")
    items: list[MealItem] = []
    accepted: list[str] = []


Key = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Text = Annotated[str, StringConstraints(max_length=1000)]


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
    TickChange | AddChange | DoneChange | RemoveChange | StapleChange | SectionChange | NameChange | ClearChange,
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


@app.post("/api/parse")
def parse(pasted: Pasted) -> dict:
    ingredients = parse_ingredients(pasted.ingredients)
    return {"ingredients": ingredients, "steps": parse_steps(pasted.instructions, ingredients)}


@app.post("/api/import")
def import_recipe(link: Link) -> dict:
    try:
        return import_link(link.url)
    except LinkError as problem:
        raise HTTPException(422, str(problem)) from None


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
