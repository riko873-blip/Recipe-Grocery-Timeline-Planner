import test from 'node:test';
import assert from 'node:assert/strict';
import { groupBy, labels } from '../src/lib/recipes.js';

const recipes = [
  { id: 1, chef: 'Ina', style: 'French' },
  { id: 2, chef: 'ina', style: 'Greek, French' },
  { id: 3, chef: 'Brian', style: '' },
  { id: 4 },
];
const show = (field) => groupBy(recipes, field).map((g) => [g.name, g.recipes.map((r) => r.id)]);

test('groups ignore capitals, and recipes without a name come last', () => {
  assert.deepEqual(show('chef'), [['Brian', [3]], ['Ina', [1, 2]], ['No chef yet', [4]]]);
});

test('a recipe with two styles is in both groups', () => {
  assert.deepEqual(show('style'), [['French', [1, 2]], ['Greek', [2]], ['No style yet', [3, 4]]]);
  assert.deepEqual(labels(recipes, 'style'), ['French', 'Greek']);
});
