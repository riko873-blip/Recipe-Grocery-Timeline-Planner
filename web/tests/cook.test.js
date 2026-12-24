import test from 'node:test';
import assert from 'node:assert/strict';
import { applyCook, cookState, delay, emptyCook, finish, moveServe, reopen, reverse } from '../src/lib/cook.js';
import { sameMeal, withoutRecipe } from '../src/lib/meals.js';
import { clock, parseLocal } from '../src/lib/schedule.js';

const step = (id, kind, minutes, feeds) => ({ id, title: id, kind, minutes, feeds, ingredients: [] });
// 5:05 heat, 5:10 rub, 5:20 roast, 6:30 serve; beans: 6:15 trim, 6:20 boil
const recipes = [
  { id: 1, title: 'Chicken', servings: 4, ingredients: [], steps: [step('heat', 'oven', 15, 'roast'), step('rub', 'hands', 10, 'roast'), step('roast', 'oven', 70, null)] },
  { id: 2, title: 'Beans', servings: 4, ingredients: [], steps: [step('trim', 'hands', 5, 'boil'), step('boil', 'wait', 10, null)] },
];
const meal = () => ({ serve_at: '2026-12-23T18:30', items: recipes.map((r) => ({ recipe_id: r.id, servings: 4, early: {} })), accepted: [], cook: emptyCook() });
const when = (time) => parseLocal(`2026-12-23T${time}`);
const look = (m, time) => cookState(m, recipes, when(time));
const ids = (tasks) => tasks.map((t) => t.step.id);
const find = (state, id) => state.plan.tasks.find((t) => t.step.id === id);
const starts = (state, id) => clock(new Date(state.serve.getTime() + find(state, id).start * 60000), { suffix: false });
const ends = (state, id) => clock(new Date(state.serve.getTime() + find(state, id).due * 60000), { suffix: false });

test('a step waits until what goes into it is ticked off', () => {
  const m = meal();
  let s = look(m, '17:22');
  assert.deepEqual(ids(s.now), ['rub', 'heat']);
  assert.deepEqual(ids(s.next), ['roast', 'trim', 'boil']);
  assert.equal(s.behind, 2);
  applyCook(m, finish(s, find(s, 'heat')));
  applyCook(m, finish(look(m, '17:22'), find(s, 'rub')));
  s = look(m, '17:22');
  assert.deepEqual(ids(s.now), ['roast']);
});

test('finishing late starts the next step now and says how far behind the meal is', () => {
  const m = meal();
  const s = look(m, '17:32');
  applyCook(m, finish(s, find(s, 'heat')));
  const later = look(m, '17:32');
  applyCook(m, finish(later, find(later, 'rub')));
  const roast = look(m, '17:32');
  assert.deepEqual([starts(roast, 'roast'), ends(roast, 'roast'), roast.behind], ['5:32', '6:42', 12]);
  applyCook(m, delay(roast, 15));
  const moved = look(m, '17:32');
  assert.deepEqual([m.serve_at, ends(moved, 'roast'), starts(moved, 'trim'), moved.behind], ['2026-12-23T18:45', '6:42', '6:30', 0]);
});

test('a delay leaves food that is already cooking alone and gives hands-on jobs longer', () => {
  const m = meal();
  let s = look(m, '17:20');
  applyCook(m, finish(s, find(s, 'heat')));
  applyCook(m, finish(look(m, '17:20'), find(s, 'rub')));
  s = look(m, '18:17');
  applyCook(m, delay(s, 10));
  s = look(m, '18:17');
  assert.deepEqual(ids(s.now), ['trim', 'roast']);
  assert.deepEqual([ends(s, 'roast'), starts(s, 'trim'), ends(s, 'trim'), starts(s, 'boil')], ['6:30', '6:15', '6:30', '6:30']);
  // A second delay still doesn't move the roast.
  applyCook(m, delay(s, 5));
  assert.equal(ends(look(m, '18:17'), 'roast'), '6:30');
});

test('ticking a later step ticks what came before, and unticking undoes what came after', () => {
  const m = meal();
  const s = look(m, '17:20');
  applyCook(m, finish(s, find(s, 'roast')));
  assert.deepEqual(ids(look(m, '17:20').done).sort(), ['heat', 'roast', 'rub']);
  applyCook(m, reopen(look(m, '17:20'), find(s, 'rub')));
  assert.deepEqual(ids(look(m, '17:20').done), ['heat']);
});

test('undo puts everything back', () => {
  const m = meal();
  applyCook(m, finish(look(m, '17:32'), find(look(m, '17:32'), 'roast')));
  const before = structuredClone(m);
  const change = delay(look(m, '17:32'), 10);
  const undo = reverse(m, change);
  applyCook(m, change);
  assert.notDeepEqual(m, before);
  applyCook(m, undo);
  assert.deepEqual(m, before);
});

test('a new serving time is a delay while cooking, and a fresh start on another day', () => {
  const m = meal();
  assert.equal(moveServe(m, recipes, '2026-12-23T18:45', when('17:00')), null);
  const s = look(m, '17:20');
  applyCook(m, finish(s, find(s, 'rub')));
  assert.equal(moveServe(m, recipes, '2026-12-23T18:45', when('17:21')).serve_at, '2026-12-23T18:45');
  assert.equal(moveServe(m, recipes, '2026-12-25T18:30', when('17:21')), null);
});

test('saved meals', () => {
  const m = meal();
  const saved = { id: 1, name: 'Roast night', items: [...structuredClone(m.items)].reverse(), accepted: [] };
  assert.ok(sameMeal(saved, m));
  m.items[0].servings = 6;
  assert.ok(!sameMeal(saved, m));
  assert.deepEqual(withoutRecipe([saved], 1)[0].items.map((i) => i.recipe_id), [2]);
  assert.deepEqual(withoutRecipe(withoutRecipe([saved], 1), 2), []);
});
