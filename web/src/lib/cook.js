// Works out where the cooking has got to, and what a delay moves.
// A step counts as under way once its time has come and everything that goes into it is ticked off.
import { at, mealPlan, parseLocal, toLocalText } from './schedule.js';

export const emptyCook = () => ({ done: [], got: [], held: {} });
export const cooking = (meal) => meal.cook.done.length > 0 || Object.keys(meal.cook.held).length > 0;

/** Applies a change to the meal, the same way the server does. */
export function applyCook(meal, { done = {}, got = {}, held = {}, serve_at }) {
  meal.cook ??= emptyCook();
  const { cook } = meal;
  const list = (old, change) => [...old.filter((k) => !(k in change)), ...Object.keys(change).filter((k) => change[k])];
  cook.done = list(cook.done, done);
  cook.got = list(cook.got, got);
  for (const [key, times] of Object.entries(held)) {
    if (times) cook.held[key] = times;
    else delete cook.held[key];
  }
  if (serve_at) meal.serve_at = serve_at;
}

const feeders = (plan, task) => plan.tasks.filter((t) => t.dish === task.dish && t.step.feeds === task.step.id);
const consumer = (plan, task) => plan.tasks.find((t) => t.dish === task.dish && t.step.id === task.step.feeds);

/**
 * Sorts the meal's steps into now, next (not started yet) and done.
 * `behind` is how many minutes late the meal will be if nothing changes.
 */
export function cookState(meal, recipes, now) {
  const plan = mealPlan(meal, recipes);
  const serve = parseLocal(meal.serve_at);
  const minutes = Math.floor((now - serve) / 60000);
  const ticked = new Set(meal.cook.done);
  const isDone = (t) => ticked.has(t.key);
  const left = plan.tasks.filter((t) => !isDone(t));
  const underWay = (t) => t.start <= minutes && feeders(plan, t).every(isDone);
  const hands = (t) => Number(t.step.kind === 'hands');
  const current = left.filter(underWay).sort((a, b) => hands(b) - hands(a) || a.due - b.due);
  return {
    plan,
    serve,
    minutes,
    now: current,
    next: left.filter((t) => !current.includes(t)),
    done: plan.tasks.filter(isDone),
    behind: Math.max(0, ...current.map((t) => Math.max(minutes, t.due) - t.neededAt)),
  };
}

const text = (state, minutes) => toLocalText(at(state.serve, minutes));

/** Ticks a step off, with everything that had to come before it. */
export function finish(state, task) {
  const done = {};
  const tick = (t) => {
    done[t.key] = true;
    feeders(state.plan, t).forEach(tick);
  };
  tick(task);
  // The step it leads to starts now if this one finished late.
  const next = consumer(state.plan, task);
  const ready = next && feeders(state.plan, next).every((t) => done[t.key] || state.done.includes(t));
  if (!ready || next.start >= state.minutes || state.done.includes(next)) return { done };
  return { done, held: { [next.key]: { start: text(state, state.minutes), end: text(state, state.minutes + next.step.minutes) } } };
}

/** Unticks a step, and any later ones that needed it. */
export function reopen(state, task) {
  const done = { [task.key]: false };
  const held = {};
  for (let t = consumer(state.plan, task); t; t = consumer(state.plan, t)) {
    done[t.key] = false;
    held[t.key] = null;
  }
  return { done, held };
}

/**
 * Serves later (or sooner) by some minutes. Steps not started yet move with it, and so
 * does the end of a hands-on job. Food already in the oven or on the stove can't wait, so it keeps its time.
 */
export function delay(state, by) {
  const held = {};
  for (const t of state.done) held[t.key] = { start: text(state, t.start), end: text(state, t.end) };
  for (const t of state.now) {
    held[t.key] = { start: text(state, t.start), end: t.step.kind === 'hands' ? null : text(state, t.due) };
  }
  return { held, serve_at: text(state, by) };
}

/** The change that puts everything `change` touches back as it is in `meal` now. */
export function reverse(meal, change) {
  const { cook } = meal;
  const flags = (now, touched = {}) => Object.fromEntries(Object.keys(touched).map((k) => [k, now.includes(k)]));
  return {
    done: flags(cook.done, change.done),
    got: flags(cook.got, change.got),
    held: Object.fromEntries(Object.keys(change.held ?? {}).map((k) => [k, cook.held[k] ? { ...cook.held[k] } : null])),
    ...(change.serve_at ? { serve_at: meal.serve_at } : {}),
  };
}

const SAME_MEAL = 6 * 60; // a bigger move than this is a new day, not a delay

/** A new serving time while cooking is a delay. Otherwise returns null: the cooking hasn't begun, or starts over. */
export function moveServe(meal, recipes, serveAt, now) {
  if (!cooking(meal)) return null;
  const by = Math.round((parseLocal(serveAt) - parseLocal(meal.serve_at)) / 60000);
  return Math.abs(by) > SAME_MEAL ? null : delay(cookState(meal, recipes, now), by);
}
