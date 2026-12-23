// Shows amounts as imperial first, then metric in brackets: 1 lb (450 g).

const GRAMS = { oz: 28.3495, lb: 453.592, g: 1, kg: 1000 };
const ML = { tsp: 5, tbsp: 15, 'fl oz': 30, cup: 240, pint: 480, quart: 960, gallon: 3840, ml: 1, cl: 10, dl: 100, l: 1000 };
const METRIC = new Set(['g', 'kg', 'ml', 'cl', 'dl', 'l']);
const FRACTIONS = [[0, ''], [1 / 8, '⅛'], [1 / 4, '¼'], [1 / 3, '⅓'], [1 / 2, '½'], [2 / 3, '⅔'], [3 / 4, '¾'], [1, '']];

const EIGHTHS = [...FRACTIONS, [3 / 8, '⅜'], [5 / 8, '⅝'], [7 / 8, '⅞']];

export function fraction(value, marks = FRACTIONS) {
  if (value >= 20) return String(Math.round(value));
  const whole = Math.floor(value + 1e-9);
  const rest = value - whole;
  const [near, mark] = marks.reduce((best, f) => (Math.abs(f[0] - rest) < Math.abs(best[0] - rest) ? f : best));
  const total = whole + (near === 1 ? 1 : 0);
  if (!total && !mark) return value > 0 ? '⅛' : '0';
  return `${total || ''}${mark}`;
}

/** Rounds metric amounts to numbers you can read off a scale or jug. */
export function handy(value, unit = 'g') {
  if (value < 1) return Math.round(value * 10) / 10;
  if (value < 5) return Math.ceil(value * 2 - 0.5) / 2;
  const step = value < 20 ? 1 : value < 200 ? 5 : value >= 1000 ? 50 : unit === 'ml' ? 10 : 25;
  return Math.round(value / step) * step;
}

/** A recipe written in metric keeps its own numbers: 265 g stays 265 g. */
function exact(value) {
  return value < 10 ? Math.round(value * 10) / 10 : Math.round(value);
}

function metricText(value, small, large, tidy) {
  const round = tidy(value, small);
  return round >= 1000 ? `${Number((round / 1000).toFixed(2))} ${large}` : `${round} ${small}`;
}

function imperialWeight(grams) {
  const oz = grams / GRAMS.oz;
  return oz < 15.5 ? [oz, 'oz'] : [grams / GRAMS.lb, 'lb'];
}

function imperialVolume(ml) {
  if (ml < 14) return [ml / ML.tsp, 'tsp'];
  if (ml < 60) return [ml / ML.tbsp, 'tbsp'];
  return ml < 3800 ? [ml / ML.cup, 'cup'] : [ml / ML.quart, 'quart'];
}

const PLURAL = new Set(['cup', 'pint', 'quart', 'gallon']);
const SAME = new Set(['tsp', 'tbsp', 'fl oz', 'oz', 'lb', 'g', 'kg', 'ml', 'cl', 'dl', 'l', '']);
function unitText(unit, qty) {
  if (qty <= 1 || (SAME.has(unit) && !PLURAL.has(unit))) return unit;
  if (unit === 'leaf') return 'leaves';
  return /(?:s|x|ch|sh)$/.test(unit) ? `${unit}es` : `${unit}s`;
}

function one(amount, factor) {
  const low = amount.qty * factor;
  const high = amount.max ? amount.max * factor : null;
  const { unit } = amount;
  const table = GRAMS[unit] ? GRAMS : ML[unit] ? ML : null;
  if (!table) return { main: `${range(low, high)} ${unitText(unit, high ?? low)}`.trim(), metric: '' };

  const [small, large] = table === GRAMS ? ['g', 'kg'] : ['ml', 'l'];
  const convert = table === GRAMS ? imperialWeight : imperialVolume;
  const base = low * table[unit];
  const top = (high ?? low) * table[unit];
  // Keep the recipe's own unit unless it is metric or scaling made it awkward.
  let shown = unit;
  if (METRIC.has(unit) || factor !== 1) shown = convert(top)[1];
  const per = table[shown];
  const tidy = METRIC.has(unit) ? exact : handy;
  const metric = high
    ? `${metricText(base, small, large, tidy).replace(/ \w+$/, (u) => (tidy(base, small) < 1000 && tidy(top, small) < 1000 ? '' : u))}–${metricText(top, small, large, tidy)}`
    : metricText(base, small, large, tidy);
  // Fractions are too coarse for a few grams of yeast: 2 g is 0.07 oz.
  if (shown === 'oz' && METRIC.has(unit) && top / per < 1) {
    const decimal = (v) => String(Number(v.toFixed(v < 0.1 ? 2 : 1)));
    const [a, b] = [decimal(base / per), decimal(top / per)];
    return { main: `${a === b ? a : `${a}–${b}`} oz`, metric };
  }
  return { main: `${range(base / per, high ? top / per : null, shown === 'lb' ? EIGHTHS : FRACTIONS)} ${unitText(shown, top / per)}`, metric };
}

function range(low, high, marks) {
  const a = fraction(low, marks);
  const b = high ? fraction(high, marks) : a;
  return a === b ? a : `${a}–${b}`;
}

/** Amount of an ingredient for the servings being cooked. */
export function amountText(ingredient, factor = 1) {
  const parts = (ingredient.amounts ?? []).filter((a) => a.qty > 0).map((a) => one(a, factor));
  if (!parts.length) return '';
  const main = parts.map((p) => p.main).join(' + ');
  const metric = parts.every((p) => p.metric) ? ` (${parts.map((p) => p.metric).join(' + ')})` : '';
  const size = ingredient.size ? ` (${ingredient.size})` : '';
  return main + size + metric;
}

export const celsius = (f) => Math.round(((f - 32) * 5) / 9 / 10) * 10;
export const tempText = (f) => `${f}°F (${celsius(f)}°C)`;

/** An amount in its base unit: { kind: 'g' | 'ml' | 'n:clove', value }. */
export function baseAmount({ qty, unit }, size = '') {
  if (GRAMS[unit]) return { kind: 'g', value: qty * GRAMS[unit] };
  if (ML[unit]) return { kind: 'ml', value: qty * ML[unit] };
  return { kind: `n:${unit}${size ? `|${size}` : ''}`, value: qty };
}

/** Text for added-up amounts. `units` holds the units the recipes used, by kind. */
export function totalText(total, units) {
  return Object.entries(total)
    .map(([kind, value]) => {
      if (kind.startsWith('n:')) {
        const [unit, size] = kind.slice(2).split('|');
        return amountText({ amounts: [{ qty: value, unit }], size });
      }
      const table = kind === 'g' ? GRAMS : ML;
      const used = [...units[kind]];
      // All metric: keep exact grams. One shared unit: keep it. Otherwise pick a sensible one.
      let unit = kind;
      if (!used.every((u) => METRIC.has(u))) {
        unit = used.length === 1 ? used[0] : (kind === 'g' ? imperialWeight : imperialVolume)(value)[1];
        if (used.length === 1) return amountText({ amounts: [{ qty: value / table[unit], unit }] }, tooMany(value / table[unit], unit) ? 1.0000001 : 1);
      }
      return amountText({ amounts: [{ qty: value / table[unit], unit }] });
    })
    .join(' + ');
}

/** 24 tbsp or 40 oz is better read in a bigger unit. */
const tooMany = (qty, unit) => ({ tsp: 6, tbsp: 8, oz: 16, 'fl oz': 16, cup: 16 })[unit] <= qty;
