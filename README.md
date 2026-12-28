# Meal timeline

Combines several recipes into one chart, counted back from a serving time. Ingredients sit in rows on the left, and step boxes merge to the right until everything is served.

Recipes come from a web link or are pasted in as text. The meal also makes a grocery list, sorted by store section and shared between phones. Meals can be saved and brought back, and a cooking view shows the step on now, what comes next, and moves the plan when you run late. Step help can be full, with cooking terms explained and what to get out, or brief for experienced cooks; each phone keeps its own choice. Everyone signs in with one shared password. Reading recipes from photos comes later.

## Install it on a home server

Needs git and Docker with the Compose plugin. Works on a Raspberry Pi 5 (64-bit). The app uses port 9930 over plain http, so keep it to your home network or a VPN such as Tailscale, and don't forward the port from your router.

```bash
git clone https://github.com/riko873-blip/recipe-grocery-timeline-planner.git ~/meal-timeline
cd ~/meal-timeline
cp .env.example .env        # then set BACKUP_DIR, and APP_USER if `id -u` isn't 1000
mkdir -p data /path/to/backups/meal-timeline     # the same folder as BACKUP_DIR
docker compose up -d --build
docker compose exec app python -m server.login   # choose the shared password
```

Open `http://<server address>:9930` and sign in. Nobody can get in until the password is set. Run the last command again to change it, which signs everyone out.

**Update:** `git pull && docker compose up -d --build`

**Backups:** the app copies its database to `BACKUP_DIR` once a day and keeps the last 30 copies. If that stops working for two days, `docker ps` shows the app as unhealthy, and `docker compose logs app` says why.

**Restore a backup:** this replaces everything in the app, including the password, with what the copy holds.

```bash
docker compose stop app
cp data/meals.db data/meals-before-restore.db
cp /path/to/backups/meal-timeline/meals-YYYY-MM-DD.db data/meals.db
docker compose start app
```

**Remove it:** `docker compose down --rmi local`. Recipes stay in `data` and the backup folder until you delete them.

## Run it for development

Needs Python 3.11+ and Node 22+.

```bash
python -m venv .venv && . .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cd web && npm ci && npm run build && cd ..
python -m server.login                          # choose a password
uvicorn server.main:app --port 9930
```

Then open http://localhost:9930. Recipes are kept in `data/meals.db`; set `MEAL_DB` to put that file elsewhere, and `MEAL_BACKUPS` to a folder to turn on daily copies.

## Test it

```bash
pip install -r requirements-dev.txt && python -m pytest
cd web && npm test
```

## How it fits together

| Part | Job |
| --- | --- |
| `server/links.py` | Fetches a recipe page and finds the recipe in it. Refuses addresses on the home network |
| `server/pictures.py` | Copies a recipe's picture from its web page and shrinks it. At start, looks up what older recipes lack |
| `server/ingredients.py` | Splits ingredient lines into amount, unit and name |
| `server/steps.py` | Splits instructions into steps, finds or estimates times, and matches ingredients to steps |
| `server/main.py`, `server/db.py` | API and SQLite storage |
| `server/login.py` | The shared password, and which browsers are signed in |
| `server/backup.py` | Daily copies of the database |
| `web/src/lib/schedule.js` | Counts back from serving, finds clashes, spreads out hands-on jobs, lays out the chart and fits it to a phone |
| `server/groceries.py` | Applies changes to the grocery list and makes its PDF |
| `web/src/lib/groceries.js` | Adds up ingredients, picks store sections and suggests names to merge |
| `web/src/lib/store.svelte.js` | Keeps screens in step with the server, and holds ticks made without a signal |
| `web/src/lib/recipes.js` | Groups recipes by chef and style |
| `web/src/lib/meals.js` | Compares and tidies saved meals |
| `web/src/lib/cook.js` | Works out which steps are on now while cooking, and what a delay moves |
| `web/src/lib/guide.js` | Step help: single actions, signs of doneness, tools, cooking terms and safe temperatures |
| `web/src/lib/screen.svelte.js` | What this phone is like: its width and its choice of step help |
| `web/src/lib/home.js` | Works out what the homepage says about the meal |
| `web/src/lib/units.js` | Scales amounts and shows imperial, then metric |
| `web/src/*.svelte` | Screens |

Steps read before the app joined up repeats have no `part`. The app offers to read those again, and the person checks them before they are saved.

Each step has a `feeds`: the later step that needs its result, or nothing if it goes straight to the table. The whole chart follows from that and the step lengths.

`python scripts/make_preview.py` then `npm run build:preview` (in `web`) makes a single page with sample recipes and no server.
