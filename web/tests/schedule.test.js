import test from 'node:test';
import assert from 'node:assert/strict';
import { buildPlan, layoutPlan, mealDishes, at, clock, clockOn, duration, defaultServe, earliestServe, fitWidth, parseLocal, spreadOut, ticks, toLocalText } from '../src/lib/schedule.js';

const step = (id, kind, minutes, feeds, more = {}) => ({ id, title: id, text: id, kind, minutes, feeds, ingredients: [], ...more });
const ingredients = (...ids) => ids.map((id) => ({ id, name: id }));

// The example meal from the plan, whose times were worked out by hand.
const chicken = { id: 1, ingredients: ingredients('bird', 'butter', 'garlic'), steps: [
  step('heat', 'oven', 15, 'roast', { temp: 425, preheat: true }),
  step('rub', 'hands', 10, 'roast', { ingredients: ['bird', 'butter', 'garlic'] }),
  step('roast', 'oven', 70, 'rest', { temp: 425 }),
  step('rest', 'wait', 15, 'carve'),
  step('carve', 'hands', 5, null),
] };
const potatoes = { id: 2, ingredients: ingredients('potatoes', 'oil', 'garlic'), steps: [
  step('cut', 'hands', 10, 'roast', { ingredients: ['potatoes', 'oil', 'garlic'] }),
  step('roast', 'oven', 45, null, { temp: 400 }),
] };
const beans = { id: 3, ingredients: ingredients('beans', 'butter', 'garlic'), steps: [
  step('trim', 'hands', 5, 'boil', { ingredients: ['beans'] }),
  step('boil', 'wait', 4, 'toss'),
  step('toss', 'hands', 3, null, { ingredients: ['butter', 'garlic'] }),
] };
const recipes = [chicken, potatoes, beans];
const serve = parseLocal('2026-12-23T18:30');
const meal = (early = {}) => buildPlan(mealDishes({ items: recipes.map((r) => ({ recipe_id: r.id, servings: 4, early: early[r.id] })) }, recipes));

test('the plan example starts at 4:45 and has the same columns', () => {
  const plan = meal();
  assert.equal(clock(at(serve, plan.start)), '4:45 PM');
  assert.equal(duration(plan.total), '1 h 45 min');
  assert.equal(plan.handsOn, 33);
  const columns = layoutPlan(plan).times.map((t) => clock(at(serve, t), { suffix: false }));
  assert.deepEqual(columns, ['4:45', '4:50', '5:00', '5:35', '5:45', '6:10', '6:18', '6:23', '6:25', '6:27', '6:30']);
});

test('boxes cover the rows of everything that goes into them', () => {
  const [first, , third] = layoutPlan(meal()).dishes;
  const box = (dish, id) => { const b = dish.boxes.find((x) => x.task.step.id === id); return [b.top, b.span]; };
  assert.deepEqual([box(first, 'heat'), box(first, 'rub'), box(first, 'roast'), box(first, 'carve')], [[0, 1], [1, 3], [0, 4], [0, 4]]);
  assert.deepEqual([box(third, 'trim'), box(third, 'boil'), box(third, 'toss')], [[0, 1], [0, 1], [0, 3]]);
});

test('finds the oven and hands-on clashes from the plan', () => {
  const clashes = meal().clashes.map((c) => [c.type, clock(at(serve, c.start)), clock(at(serve, c.end))]);
  assert.deepEqual(clashes, [['oven', '5:45 PM', '6:10 PM'], ['hands', '6:27 PM', '6:30 PM']]);
});

test('starting a step early moves only the steps before it', () => {
  const plan = meal({ 3: { boil: 10 } });
  const starts = Object.fromEntries(plan.tasks.filter((t) => t.recipe === beans).map((t) => [t.step.id, t.start]));
  assert.deepEqual(starts, { trim: -22, boil: -17, toss: -3 });
});

test('same oven temperature is not a clash', () => {
  const same = structuredClone(potatoes);
  same.steps[1].temp = 425;
  const plan = buildPlan(mealDishes({ items: [{ recipe_id: 1 }, { recipe_id: 2 }] }, [chicken, same]));
  assert.equal(plan.clashes.filter((c) => c.type === 'oven').length, 0);
});

test('ingredients without a step still get a row', () => {
  const recipe = { id: 9, ingredients: ingredients('a', 'b'), steps: [step('mix', 'hands', 3, null, { ingredients: ['a'] })] };
  const [dish] = layoutPlan(buildPlan([{ recipe, servings: 1 }])).dishes;
  assert.deepEqual(dish.rows.map((r) => [r.ingredient.id, !!r.loose]), [['a', false], ['b', true]]);
});

test('an empty meal and a deleted recipe do not break', () => {
  assert.equal(buildPlan([]).total, 0);
  assert.deepEqual(mealDishes({ items: [{ recipe_id: 77 }] }, recipes), []);
});

test('clock helpers', () => {
  assert.equal(toLocalText(parseLocal('2026-12-23T18:30')), '2026-12-23T18:30');
  assert.equal(clockOn(at(serve, -1440), serve), 'Tue 6:30 PM');
  assert.equal(clock(parseLocal('2026-12-23T00:05')), '12:05 AM');
  assert.equal(defaultServe(parseLocal('2026-12-23T19:00')), '2026-12-24T18:30');
  assert.equal(toLocalText(earliestServe(105, parseLocal('2026-12-23T17:01'))), '2026-12-23T18:50');
});

test('a long wait is squeezed so short steps can still be seen on a phone', () => {
  const soak = { id: 4, ingredients: [], steps: [step('soak', 'wait', 480, 'mash'), step('mash', 'hands', 10, null)] };
  const plan = buildPlan([{ recipe: soak }]);
  const { place, gaps } = fitWidth(plan);
  assert.deepEqual([place(plan.start), place(0)], [0, 1]);
  assert.ok(Math.abs(1 - place(-10) - 0.2) < 1e-9); // 10 of 490 minutes would be a sliver
  assert.deepEqual(gaps, [{ start: -490, end: -10 }]);
  assert.ok(place(-250) > place(-400));
  assert.deepEqual(ticks(plan, place), [-490, -10, 0]);
});

test('spreading out leaves one hands-on job at a time', () => {
  const dishes = mealDishes({ items: recipes.map((r) => ({ recipe_id: r.id, servings: 4 })) }, recipes);
  assert.ok(buildPlan(dishes).clashes.some((c) => c.type === 'hands'));
  const spread = spreadOut(dishes);
  assert.ok(!buildPlan(spread).clashes.some((c) => c.type === 'hands'));
  assert.deepEqual(dishes[0].early, {}); // the meal itself isn't touched
});

test('spreading out moves the cold dish rather than the hot one', () => {
  const fries = { id: 5, ingredients: [], steps: [step('fry', 'hands', 10, null, { text: 'Fry until crisp.' })] };
  const salad = { id: 6, ingredients: [], steps: [step('toss', 'hands', 12, null, { text: 'Toss the leaves.' })] };
  const [hot, cold] = spreadOut([{ recipe: fries }, { recipe: salad }]);
  assert.deepEqual([hot.early, cold.early], [{}, { toss: 10 }]);
});
