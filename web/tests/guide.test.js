import test from 'node:test';
import assert from 'node:assert/strict';
import { actions, explain, readyWhen, tools } from '../src/lib/guide.js';

const step = (text, more = {}) => ({ id: 's1', text, kind: 'hands', minutes: 5, ingredients: [], feeds: null, preheat: false, ...more });
const terms = (s, names = []) => explain({ ingredients: names.map((name, n) => ({ id: `i${n}`, name })), steps: [].concat(s) }, [].concat(s)[0]).map((t) => t.term);

test('a step is split into single actions', () => {
  assert.deepEqual(actions('Cover with foil and bake. (See the note.) Test with a pin; it should be soft. a cake tester should go in easily.'), [
    'Cover with foil and bake. (See the note.)', 'Test with a pin; it should be soft.', 'A cake tester should go in easily.',
  ]);
  assert.deepEqual(actions(''), []);
});

test('the recipe’s own signs of doneness are found', () => {
  const cues = {
    'Fry for 4 min per side until golden and crispy': 'Golden and crispy',
    'Cook, stirring often, until softened, about 5 minutes.': 'Softened',
    'Whisk until light and fluffy, about 3 minutes.': 'Light and fluffy',
    'Roll out until the dough is about ⅛” thick and about 9” wide, dusting often.': 'The dough is about ⅛” thick and about 9” wide',
    'Test it with a pin, it should be tender with a slight bite.': 'It should be tender with a slight bite',
    'Repeat until all potatoes are used.': '',
    'Heat the pan until smoking.': '',
    'Keep in water until you’re ready to poach.': '',
    'Bake for 15 minutes.': '',
  };
  for (const [text, cue] of Object.entries(cues)) assert.equal(readyWhen(text), cue, text);
});

test('only the heat the step asks for is explained', () => {
  assert.deepEqual(terms(step('Warm over medium-high heat.')), ['Medium-high heat']);
  assert.deepEqual(terms(step('Reduce the heat to medium-low.')), ['Medium-low heat']);
  assert.deepEqual(terms(step('Warm over high heat.')), ['High heat']);
});

test('meat gets a safe temperature the last time it is cooked', () => {
  const sear = step('Sear the chicken.', { feeds: 's2', ingredients: ['i0'] });
  const roast = step('Roast for 20 minutes.', { id: 's2', kind: 'oven' });
  assert.ok(!terms([sear, roast], ['chicken thighs']).includes('Safe to eat'));
  assert.ok(terms([roast, sear], ['chicken thighs']).includes('Safe to eat'));
  assert.ok(!terms([roast, sear], ['chicken broth']).includes('Safe to eat'));
  assert.ok(!terms(step('Roast until the internal temperature is 165°F.', { ingredients: ['i0'] }), ['chicken']).includes('Safe to eat'));
});

test('tools are named once, and not for words that only look like them', () => {
  assert.deepEqual(tools('Slice potatoes thinly using a mandoline.'), ['mandoline']);
  assert.deepEqual(tools('Line with parchment cut to size.'), ['parchment paper']);
});
