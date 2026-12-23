# Meal timeline

Combines several recipes into one chart, counted back from a serving time. Ingredients sit in rows on the left, and step boxes merge to the right until everything is served.

Recipes come from a web link or are pasted in as text. The meal also makes a grocery list, sorted by store section and shared between phones. The homepi install and photos come later. There is no login yet, so keep it on your own machine until the install stage adds one.

## Run it

Needs Python 3.11+ and Node 22+.

```bash
python -m venv .venv && . .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cd web && npm ci && npm run build && cd ..
uvicorn server.main:app --port 9930
```

Then open http://localhost:9930. Recipes are kept in `data/meals.db`; set `MEAL_DB` to put that file elsewhere.

## Test it

```bash
pip install -r requirements-dev.txt && python -m pytest
cd web && npm test
```

## How it fits together

| Part | Job |
| --- | --- |
| `server/links.py` | Fetches a recipe page and finds the recipe in it. Refuses addresses on the home network |
| `server/ingredients.py` | Splits ingredient lines into amount, unit and name |
| `server/steps.py` | Splits instructions into steps, finds or estimates times, and matches ingredients to steps |
| `server/main.py`, `server/db.py` | API and SQLite storage |
| `web/src/lib/schedule.js` | Counts back from serving, finds clashes, lays out the chart |
| `server/groceries.py` | Applies changes to the grocery list and makes its PDF |
| `web/src/lib/groceries.js` | Adds up ingredients, picks store sections and suggests names to merge |
| `web/src/lib/store.svelte.js` | Keeps screens in step with the server, and holds ticks made without a signal |
| `web/src/lib/units.js` | Scales amounts and shows imperial, then metric |
| `web/src/*.svelte` | Screens |

Each step has a `feeds`: the later step that needs its result, or nothing if it goes straight to the table. The whole chart follows from that and the step lengths.

`python scripts/make_preview.py` then `npm run build:preview` (in `web`) makes a single page with sample recipes and no server.
