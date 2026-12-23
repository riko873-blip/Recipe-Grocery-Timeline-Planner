import test from 'node:test';
import assert from 'node:assert/strict';
import { amountText, tempText } from '../src/lib/units.js';

const show = (qty, unit, factor, max, more) => amountText({ amounts: [{ qty, unit, max }], ...more }, factor);

test('imperial first, metric in brackets', () => {
  assert.equal(show(1, 'lb'), '1 lb (450 g)');
  assert.equal(show(2, 'lb'), '2 lb (900 g)');
  assert.equal(show(4, 'tbsp'), '4 tbsp (60 ml)');
  assert.equal(show(0.5, 'tsp'), '½ tsp (2.5 ml)');
  assert.equal(show(1.5, 'cup'), '1½ cups (360 ml)');
});

test('metric recipes are converted', () => {
  assert.equal(show(450, 'g'), '1 lb (450 g)');
  assert.equal(show(113, 'g'), '4 oz (113 g)');
  assert.equal(show(1.3, 'kg'), '2⅞ lb (1.3 kg)');
  assert.equal(show(265, 'g'), '9⅓ oz (265 g)');
  assert.equal(show(8, 'g'), '0.3 oz (8 g)');
  assert.equal(show(2, 'g', 1.5), '0.1 oz (3 g)');
  assert.equal(show(1, 'g'), '0.04 oz (1 g)');
  assert.equal(show(2, 'l'), '8⅓ cups (2 l)');
});

test('servings scale amounts and pick a sensible unit', () => {
  assert.equal(show(4, 'tbsp', 2), '½ cup (120 ml)');
  assert.equal(show(3, 'clove', 2), '6 cloves');
  assert.equal(show(1, '', 1.5), '1½');
  assert.equal(show(8, 'oz', 2), '1 lb (450 g)');
});

test('ranges, tins, compound amounts and no amount', () => {
  assert.equal(show(2, 'clove', 1, 3), '2–3 cloves');
  assert.equal(show(1, 'can', 2, null, { size: '14 oz' }), '2 cans (14 oz)');
  assert.equal(amountText({ amounts: [{ qty: 0.5, unit: 'cup' }, { qty: 2, unit: 'tbsp' }] }), '½ cup + 2 tbsp (120 ml + 30 ml)');
  assert.equal(amountText({ amounts: [] }), '');
});

test('oven temperatures', () => {
  assert.equal(tempText(425), '425°F (220°C)');
  assert.equal(tempText(400), '400°F (200°C)');
  assert.equal(tempText(350), '350°F (180°C)');
});
