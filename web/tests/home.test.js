import test from 'node:test';
import assert from 'node:assert/strict';
import { dayText, lanes, marks, progress } from '../src/lib/home.js';
import { buildPlan, parseLocal } from '../src/lib/schedule.js';

const step = (id, kind, minutes, feeds) => ({ id, title: id, kind, minutes, feeds, ingredients: [] });
const recipe = { id: 1, title: 'Chicken', steps: [step('heat', 'oven', 15, 'roast'), step('rub', 'hands', 10, 'roast'), step('roast', 'oven', 70, null)] };
const plan = buildPlan([{ recipe }]); // 5:05 heat, 5:10 rub, 5:20 roast, 6:30 serve
const serve = parseLocal('2026-12-23T18:30');
const when = (time) => {
  const p = progress(plan, serve, parseLocal(`2026-12-23T${time}`));
  return [p.stage, p.current.map((t) => t.step.id), p.next.map((t) => t.step.id)];
};

test('says what is cooking now and what comes next', () => {
  assert.deepEqual(when('16:00'), ['before', [], ['heat']]);
  assert.deepEqual(when('17:05'), ['cooking', ['heat'], ['rub']]);
  assert.deepEqual(when('17:12'), ['cooking', ['rub', 'heat'], ['roast']]);
  assert.deepEqual(when('17:20'), ['cooking', ['roast'], []]);
  assert.deepEqual(when('18:30'), ['served', [], []]);
  assert.deepEqual(when('19:30'), ['over', [], []]);
});

test('steps at the same time get their own line', () => {
  const { placed, count } = lanes(plan.tasks);
  assert.equal(count, 2);
  assert.deepEqual(placed.map((p) => [p.task.step.id, p.lane]), [['heat', 0], ['rub', 1], ['roast', 0]]);
});

test('marks fall on round clock times and stay few', () => {
  assert.deepEqual(marks(plan, serve), [-60, -30]);
  const slow = buildPlan([{ recipe: { ...recipe, steps: [step('rise', 'wait', 3000, null)] } }]);
  assert.ok(marks(slow, serve).length <= 5);
  assert.deepEqual(marks(buildPlan([]), serve), []);
});

test('names the day the way people do', () => {
  const now = parseLocal('2026-12-23T12:00');
  const days = ['2026-12-23T18:30', '2026-12-24T18:30', '2026-12-26T18:30', '2027-01-08T18:30', '2026-12-22T18:30'];
  assert.deepEqual(days.map((d) => dayText(parseLocal(d), now)), ['today', 'tomorrow', 'Saturday', 'Fri, Jan 8', 'yesterday']);
});
