// Works out when every step starts, counting back from serving time.
// All times here are whole minutes relative to serving: -105 is 1 h 45 min before.

/** Meal items joined to their recipes. Recipes that no longer exist are skipped. */
export function mealDishes(meal, recipes) {
  return meal.items.flatMap((item) => {
    const recipe = recipes.find((r) => r.id === item.recipe_id);
    return recipe ? [{ recipe, servings: item.servings, early: item.early ?? {} }] : [];
  });
}

/** The plan for the current meal, with the steps already cooked or under way kept at their real times. */
export function mealPlan(meal, recipes) {
  const serve = meal.serve_at && parseLocal(meal.serve_at);
  const minutes = (text) => Math.round((parseLocal(text) - serve) / 60000);
  const held = Object.entries(serve ? (meal.cook?.held ?? {}) : {}).map(([key, h]) => [key, { start: minutes(h.start), end: h.end ? minutes(h.end) : undefined }]);
  return buildPlan(mealDishes(meal, recipes), Object.fromEntries(held));
}

export function buildPlan(dishes, held = {}) {
  const tasks = [];
  dishes.forEach(({ recipe, early = {} }, dish) => {
    const byId = new Map();
    // A step only ever feeds a later one, so going backwards meets each consumer first.
    for (const step of [...recipe.steps].reverse()) {
      const neededAt = step.feeds ? (byId.get(step.feeds)?.start ?? 0) : 0;
      const key = `${recipe.id}.${step.id}`;
      const fixed = held[key];
      // `due` is when it will really finish. The chart never draws that after it's needed.
      const due = fixed?.end ?? neededAt - (early[step.id] ?? 0);
      const end = Math.min(due, neededAt);
      const start = fixed ? Math.min(fixed.start, end - 1) : end - step.minutes;
      const task = { key, dish, recipe, step, start, end, due, neededAt };
      byId.set(step.id, task);
      tasks.push(task);
    }
  });
  tasks.sort((a, b) => a.start - b.start || a.dish - b.dish || a.end - b.end);
  const start = Math.min(0, ...tasks.map((t) => t.start));
  return {
    dishes,
    tasks,
    start,
    total: 0 - start,
    handsOn: tasks.reduce((sum, t) => sum + (t.step.kind === 'hands' ? t.step.minutes : 0), 0),
    clashes: [...ovenClashes(tasks), ...handsClashes(tasks)].sort((a, b) => a.start - b.start),
  };
}

function ovenClashes(tasks) {
  // Heating an oven that another dish is already using is not a clash by itself.
  const baking = tasks.filter((t) => t.step.kind === 'oven' && t.step.temp && !t.step.preheat);
  const clash = (now) => new Set(now.map((t) => t.step.temp)).size > 1;
  return overlaps(baking, clash).map((c) => ({ ...c, type: 'oven', id: `oven:${ids(c, (t) => `${t.key}@${t.step.temp}`)}` }));
}

function handsClashes(tasks) {
  const busy = tasks.filter((t) => t.step.kind === 'hands');
  return overlaps(busy, (now) => now.length > 1).map((c) => ({ ...c, type: 'hands', id: `hands:${ids(c, (t) => t.key)}` }));
}

const ids = (clash, name) => clash.tasks.map(name).sort().join(':');

/** Stretches of time where the tasks under way conflict. */
function overlaps(tasks, conflict) {
  const edges = [...new Set(tasks.flatMap((t) => [t.start, t.end]))].sort((a, b) => a - b);
  const found = [];
  for (let i = 0; i < edges.length - 1; i++) {
    const now = tasks.filter((t) => t.start < edges[i + 1] && t.end > edges[i]);
    if (!conflict(now)) continue;
    const last = found.at(-1);
    // One long busy stretch is one warning, not one for every change within it.
    if (last?.end === edges[i]) {
      last.end = edges[i + 1];
      last.tasks.push(...now.filter((t) => !last.tasks.includes(t)));
    } else {
      found.push({ start: edges[i], end: edges[i + 1], tasks: now });
    }
  }
  return found;
}

/**
 * Places the plan on a grid. Columns are the moments when something starts or ends.
 * Rows are ingredients, with each step box covering the rows of everything that goes into it.
 */
export function layoutPlan(plan) {
  const times = [...new Set([0, ...plan.tasks.flatMap((t) => [t.start, t.end])])].sort((a, b) => a - b);
  const column = new Map(times.map((t, i) => [t, i]));
  const dishes = plan.dishes.map(({ recipe, servings }, dish) => {
    const tasks = plan.tasks.filter((t) => t.dish === dish);
    const byId = new Map(tasks.map((t) => [t.step.id, t]));
    const rows = [];
    const boxes = [];
    const placed = new Set();

    const place = (task) => {
      const top = rows.length;
      recipe.steps.filter((s) => s.feeds === task.step.id).forEach((s) => place(byId.get(s.id)));
      for (const id of task.step.ingredients) {
        const ingredient = recipe.ingredients.find((i) => i.id === id);
        // An ingredient used twice gets one row, at its first use.
        if (!ingredient || placed.has(id) || firstUse(tasks, id) !== task) continue;
        placed.add(id);
        rows.push({ ingredient, until: column.get(task.start) });
      }
      if (rows.length === top) rows.push({ until: column.get(task.start), step: task.step });
      boxes.push({
        task, top, span: rows.length - top,
        from: column.get(task.start), to: column.get(task.end), needed: column.get(task.neededAt) ?? column.get(task.end),
      });
    };
    recipe.steps.filter((s) => !s.feeds || !byId.has(s.feeds)).forEach((s) => place(byId.get(s.id)));
    for (const ingredient of recipe.ingredients) {
      if (!placed.has(ingredient.id)) rows.push({ ingredient, loose: true });
    }
    return { recipe, servings, rows, boxes };
  });
  return { times, dishes };
}

function firstUse(tasks, id) {
  return tasks.find((t) => t.step.ingredients.includes(id));
}

// --- clock times ---------------------------------------------------------

/** "2026-12-23T18:30" as a local Date. */
export function parseLocal(text) {
  const [date, time] = text.split('T');
  const [y, m, d] = date.split('-').map(Number);
  const [h, min] = time.split(':').map(Number);
  return new Date(y, m - 1, d, h, min);
}

export function toLocalText(date) {
  const two = (n) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${two(date.getMonth() + 1)}-${two(date.getDate())}T${two(date.getHours())}:${two(date.getMinutes())}`;
}

export const at = (serve, minutes) => new Date(serve.getTime() + minutes * 60000);

export function clock(date, { suffix = true } = {}) {
  const h = date.getHours();
  const text = `${h % 12 || 12}:${String(date.getMinutes()).padStart(2, '0')}`;
  return suffix ? `${text} ${h < 12 ? 'AM' : 'PM'}` : text;
}

export const dayName = (date) => date.toLocaleDateString('en-US', { weekday: 'short' });
export const sameDay = (a, b) => a.toDateString() === b.toDateString();

/** Clock time, with the day when it is not the serving day. */
export function clockOn(date, serve) {
  return sameDay(date, serve) ? clock(date) : `${dayName(date)} ${clock(date)}`;
}

export function duration(minutes) {
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  if (!h) return `${m} min`;
  return m ? `${h} h ${m} min` : `${h} h`;
}

/** Tonight at 6:30, or tomorrow once that has passed. */
export function defaultServe(now = new Date()) {
  const serve = new Date(now.getFullYear(), now.getMonth(), now.getDate(), 18, 30);
  if (serve <= now) serve.setDate(serve.getDate() + 1);
  return toLocalText(serve);
}

/** Soonest serving time if you start now, on the next five minutes. */
export function earliestServe(total, now = new Date()) {
  const five = 5 * 60000;
  return new Date(Math.ceil((now.getTime() + total * 60000) / five) * five);
}

// --- fitting a phone -------------------------------------------------------

const LONGEST = 40; // minutes with nothing starting or ending that are drawn to scale

/**
 * Fits the whole plan in one screen's width. Long stretches where nothing starts or ends
 * are squeezed, so an overnight soak doesn't crush everything else.
 * `place` turns minutes into 0 to 1. `gaps` are the squeezed stretches.
 */
export function fitWidth(plan) {
  const times = [...new Set([plan.start, 0, ...plan.tasks.flatMap((t) => [t.start, t.end])])].sort((a, b) => a - b);
  const gaps = [];
  const at = [0];
  for (let i = 1; i < times.length; i++) {
    const length = times[i] - times[i - 1];
    if (length > LONGEST) gaps.push({ start: times[i - 1], end: times[i] });
    at.push(at[i - 1] + Math.min(length, LONGEST));
  }
  const all = at.at(-1) || 1;
  function place(minutes) {
    const next = times.findIndex((t) => t >= minutes);
    if (next <= 0) return next ? 1 : 0;
    const share = (minutes - times[next - 1]) / (times[next] - times[next - 1]);
    return (at[next - 1] + share * (at[next] - at[next - 1])) / all;
  }
  return { place, gaps };
}

/** Moments to label along the fitted width, at least `apart` (0 to 1) from each other. Always has both ends. */
export function ticks(plan, place, apart = 0.19) {
  const chosen = [plan.start, 0];
  const times = [...new Set(plan.tasks.flatMap((t) => [t.start, t.end]))].sort((a, b) => a - b);
  for (const time of times) {
    if (chosen.every((c) => Math.abs(place(c) - place(time)) >= apart)) chosen.push(time);
  }
  return chosen.sort((a, b) => a - b);
}

const cooked = (s) => s.kind === 'oven' || /\b(?:fry|sear|saut[eé]|grill|brown|cook|toast|bast[ei])/i.test(s.text);

/** Cooked, with only quick hands-on jobs between it and the table. */
export function servedHot(task) {
  let hot = cooked(task.step);
  for (let s = task.step; (s = task.recipe.steps.find((x) => x.id === s.feeds)); ) if (s.kind !== 'hands') hot = false;
  return hot;
}

/** In a hot pan, with the next job in that pan straight after. */
function midway(task) {
  const next = task.recipe.steps.find((s) => s.id === task.step.feeds);
  return !!next && next.kind === 'hands' && cooked(task.step) && cooked(next);
}

/**
 * Finds how much earlier to finish some steps so that no two hands-on jobs overlap.
 * Works from serving backwards, each time moving the job that minds it least: a small shift is
 * better than a big one, and food that's served hot is better not kept waiting.
 * Returns the dishes with new `early` minutes, or null if there's no sensible way.
 */
export function spreadOut(dishes) {
  const spread = dishes.map((d) => ({ ...d, early: { ...d.early } }));
  for (let turn = 0; turn < 500; turn++) {
    const busy = buildPlan(spread).tasks.filter((t) => t.step.kind === 'hands');
    let last = null;
    for (const a of busy) {
      for (const b of busy) {
        if (a.key < b.key && a.start < b.end && b.start < a.end) {
          const end = Math.min(a.end, b.end);
          if (!last || end > last.end) last = { a, b, end };
        }
      }
    }
    if (!last) return spread;
    const { a, b } = last;
    const cost = (t, other) => (t.end - other.start) * (servedHot(t) || midway(t) ? 5 : 1);
    const [move, stay] = cost(a, b) <= cost(b, a) ? [a, b] : [b, a];
    const { early } = spread[move.dish];
    early[move.step.id] = (early[move.step.id] ?? 0) + move.end - stay.start;
    if (early[move.step.id] > 720) return null;
  }
  return null;
}
