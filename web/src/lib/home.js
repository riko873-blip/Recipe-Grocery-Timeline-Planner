// What the homepage says about the meal.
import { at, sameDay } from './schedule.js';

const AFTER = 60; // minutes a meal stays on the homepage once it has been served

const hands = (task) => Number(task.step.kind === 'hands');

/** Where the meal stands at `now`: 'before', 'cooking', 'served' or 'over', with the steps that matter then. */
export function progress(plan, serve, now) {
  const minutes = (now - serve) / 60000;
  const stage = minutes >= AFTER ? 'over' : minutes >= 0 ? 'served' : minutes >= plan.start ? 'cooking' : 'before';
  const next = plan.tasks.find((t) => t.start > minutes);
  return {
    stage,
    minutes,
    // What needs your hands comes first, then whatever finishes soonest.
    current: stage === 'cooking' ? plan.tasks.filter((t) => t.start <= minutes && t.end > minutes).sort((a, b) => hands(b) - hands(a) || a.end - b.end) : [],
    // Steps that start together are one thing to get ready for.
    next: next ? plan.tasks.filter((t) => t.start === next.start) : [],
  };
}

/** Puts a dish's steps on as few lines as possible, so none cover each other. */
export function lanes(tasks) {
  const ends = [];
  const placed = [...tasks]
    .sort((a, b) => a.start - b.start || b.end - a.end)
    .map((task) => {
      let lane = ends.findIndex((end) => end <= task.start);
      if (lane < 0) lane = ends.length;
      ends[lane] = task.end;
      return { task, lane };
    });
  return { placed, count: ends.length };
}

const GAPS = [15, 30, 60, 120, 180, 360, 720, 1440];

/** Round clock times between the start and serving, at most five, as minutes before serving. */
export function marks(plan, serve) {
  const gap = GAPS.find((g) => plan.total / g <= 5) ?? Math.ceil(plan.total / 5 / 1440) * 1440;
  const midnight = new Date(serve.getFullYear(), serve.getMonth(), serve.getDate());
  const served = (serve - midnight) / 60000;
  const found = [];
  for (let t = Math.floor(served / gap) * gap - served; t > plan.start; t -= gap) {
    // Leave room for the start and serving times at the two ends.
    if (t < -plan.total * 0.12 && t > plan.start + plan.total * 0.12) found.unshift(t);
  }
  return found;
}

/** "yesterday", "today", "tomorrow", "Friday" within a week, otherwise "Fri, Jan 8". */
export function dayText(date, now) {
  if (sameDay(date, now)) return 'today';
  if (sameDay(date, at(now, 1440))) return 'tomorrow';
  if (sameDay(date, at(now, -1440))) return 'yesterday';
  const days = (date - now) / 86400000;
  if (days > 0 && days < 6) return date.toLocaleDateString('en-US', { weekday: 'long' });
  return date.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' });
}
