import test from 'node:test';
import assert from 'node:assert/strict';
import { apply, buildList, bySection, EMPTY, exportText, itemKey, sectionFor, suggestions } from '../src/lib/groceries.js';

const ing = (qty, unit, name, more = {}) => ({ id: name, raw: name, name, names: [name], amounts: qty ? [{ qty, unit, max: null }] : [], size: '', ...more });
const recipe = (id, title, ...ingredients) => ({ id, title, servings: 4, ingredients });
const chicken = recipe(1, 'Roast chicken', ing(4, 'clove', 'garlic'), ing(4, 'tbsp', 'butter'), ing(1, '', 'whole chicken'), ing(0, '', 'salt'));
const potatoes = recipe(2, 'Roast potatoes', ing(3, 'clove', 'garlic'), ing(2, 'lb', 'potatoes'), ing(3, 'tbsp', 'olive oil'));
const beans = recipe(3, 'Green beans', ing(2, 'clove', 'garlic'), ing(2, 'tbsp', 'butter'), ing(1, 'lb', 'green beans'));
const dishes = (...recipes) => recipes.map((r) => ({ recipe: r, servings: 4 }));
const fresh = () => structuredClone(EMPTY);
const find = (items, name) => items.find((i) => i.name === name);

test('the plan example: totals and each recipe’s share', () => {
  const items = buildList(dishes(chicken, potatoes, beans), fresh());
  const garlic = find(items, 'garlic');
  assert.equal(garlic.text, '9 cloves');
  assert.deepEqual(garlic.sources.map((s) => `${s.title} ${s.text}`), ['Roast chicken 4 cloves', 'Roast potatoes 3 cloves', 'Green beans 2 cloves']);
  assert.equal(find(items, 'butter').text, '6 tbsp (90 ml)');
  assert.equal(find(items, 'green beans').text, '1 lb (450 g)');
});

test('units that convert are added, others are shown side by side', () => {
  const a = recipe(1, 'A', ing(200, 'g', 'cheddar cheese'), ing(8, 'oz', 'flour'), ing(2, 'tbsp', 'milk'));
  const b = recipe(2, 'B', ing(1, 'cup', 'cheddar cheese'), ing(1, 'lb', 'flour'), ing(1, 'cup', 'milk'));
  const items = buildList(dishes(a, b), fresh());
  assert.equal(find(items, 'cheddar cheese').text, '7 oz (200 g) + 1 cup (240 ml)');
  assert.equal(find(items, 'flour').text, '1½ lb (675 g)');
  assert.equal(find(items, 'milk').text, '1⅛ cups (270 ml)');
});

test('metric totals stay exact', () => {
  const a = recipe(1, 'A', ing(265, 'g', 'bread flour'));
  const b = recipe(2, 'B', ing(37, 'g', 'bread flour'));
  assert.equal(buildList(dishes(a, b), fresh())[0].text, '10⅔ oz (302 g)');
});

test('ranges count the top, and servings scale the list', () => {
  const a = recipe(1, 'A', { ...ing(2, 'clove', 'garlic'), amounts: [{ qty: 2, max: 3, unit: 'clove' }] });
  const [item] = buildList([{ recipe: a, servings: 8 }], fresh());
  assert.equal(item.text, '6 cloves');
  assert.equal(item.sources[0].text, '4–6 cloves');
});

test('one recipe listing an ingredient twice shows its sum', () => {
  const a = recipe(1, 'A', ing(1, 'g', 'kosher salt'), ing(2, 'g', 'kosher salt'));
  const [item] = buildList(dishes(a), fresh());
  assert.deepEqual([item.text, item.sources.length], ['0.1 oz (3 g)', 1]);
});

test('a ticked item comes back only when more is needed', () => {
  const state = fresh();
  const garlic = (...r) => find(buildList(dishes(...r), state), 'garlic');
  apply(state, { op: 'tick', key: 'garlic', bought: garlic(chicken, potatoes).total });
  assert.equal(garlic(chicken, potatoes).done, true);
  assert.equal(garlic(chicken).done, true);
  const now = garlic(chicken, potatoes, beans);
  assert.deepEqual([now.done, now.more], [false, '2 cloves']);
});

test('something without an amount can be ticked', () => {
  const state = fresh();
  apply(state, { op: 'tick', key: 'salt', bought: {} });
  assert.equal(find(buildList(dishes(chicken), state), 'salt').done, true);
});

test('names that mean the same are suggested, merged and split', () => {
  const a = recipe(1, 'A', ing(2, '', 'scallions'), ing(1, 'tbsp', 'olive oil'));
  const b = recipe(2, 'B', ing(3, '', 'green onions'), ing(2, 'tbsp', 'extra virgin olive oil'));
  const state = fresh();
  const pairs = suggestions(buildList(dishes(a, b), state), state);
  assert.deepEqual(pairs.map((p) => [p.from.key, p.to.key]), [['green onion', 'scallion'], ['extra virgin olive oil', 'olive oil']]);
  apply(state, { op: 'same', key: 'extra virgin olive oil', to: 'olive oil' });
  assert.equal(find(buildList(dishes(a, b), state), 'olive oil').text, '3 tbsp (45 ml)');
  apply(state, { op: 'split', key: 'extra virgin olive oil', to: 'olive oil' });
  const items = buildList(dishes(a, b), state);
  assert.equal(items.length, 4);
  assert.equal(suggestions(items, state).length, 1);
});

test('merging both ways round cannot loop', () => {
  const state = fresh();
  apply(state, { op: 'same', key: 'a', to: 'b' });
  apply(state, { op: 'same', key: 'b', to: 'a' });
  assert.deepEqual(state.same, { b: 'a' });
});

test('describing words do not split an item', () => {
  assert.equal(itemKey('large Eggs'), itemKey('egg'));
  assert.equal(itemKey('fresh spinach'), 'spinach');
  assert.equal(itemKey('warm water'), 'water');
  assert.notEqual(itemKey('crushed tomatoes'), itemKey('tomatoes'));
});

test('store sections, including the awkward ones', () => {
  const expected = {
    Produce: ['garlic', 'Yukon gold potatoes', 'lemon juice', 'red bell pepper', 'fresh artichokes', 'green beans', 'parsley', 'shallot'],
    'Meat & fish': ['chicken thighs', 'ground beef', 'salmon fillets'],
    'Dairy & eggs': ['heavy cream', 'unsalted butter', 'eggs', 'cream cheese', 'sour cream', 'parmesan cheese'],
    Pantry: ['chicken broth', 'coconut milk', 'peanut butter', 'crushed tomatoes', 'rye flour', 'dry garbanzo beans', 'mayonnaise', 'baking soda', 'soy sauce', 'olive oil', 'tahini', 'molasses', 'instant yeast', 'citric acid', 'cocoa', 'cocoa powder', 'baking powder'],
    Spices: ['garlic powder', 'black pepper', 'chile flake', 'caraway', 'dried thyme', 'ground cumin', 'vanilla extract'],
  };
  for (const [section, names] of Object.entries(expected)) for (const name of names) assert.equal(sectionFor(name), section, name);
});

test('export lists what is left, one item per line, staples marked', () => {
  const state = fresh();
  apply(state, { op: 'add', id: 'x1', text: 'Paper towels', section: 'Other' });
  apply(state, { op: 'tick', key: 'whole chicken', bought: { 'n:': 1 } });
  const text = exportText(bySection(buildList(dishes(chicken), state), state.extras));
  assert.equal(text, '4 cloves garlic\n4 tbsp (60 ml) butter\nPaper towels\nCheck: salt');
});

test('clearing ticks keeps extras you have not bought', () => {
  const state = fresh();
  for (const id of ['a', 'b']) apply(state, { op: 'add', id, text: id, section: 'Other' });
  apply(state, { op: 'done', id: 'a', on: true });
  apply(state, { op: 'tick', key: 'garlic', bought: {} });
  apply(state, { op: 'clear' });
  assert.deepEqual([state.ticks, state.extras.map((e) => e.id)], [{}, ['b']]);
});

test('a deleted ingredient stays gone until a new recipe needs it', () => {
  const state = fresh();
  const garlic = find(buildList(dishes(chicken, potatoes), state), 'garlic');
  apply(state, { op: 'hide', key: garlic.key, recipes: garlic.recipes });
  const gone = (...recipes) => find(buildList(dishes(...recipes), state), 'garlic').gone;
  assert.deepEqual([gone(chicken, potatoes), gone(chicken), gone(chicken, potatoes, beans)], [true, true, false]);
  apply(state, { op: 'hide', key: garlic.key, recipes: null });
  assert.equal(gone(chicken, potatoes), false);
  apply(state, { op: 'hide', key: garlic.key, recipes: garlic.recipes });
  apply(state, { op: 'clear' });
  assert.equal(gone(chicken, potatoes), false);
});
