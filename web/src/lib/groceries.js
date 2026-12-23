// Turns the meal's recipes into one shopping list.
import { amountText, baseAmount, totalText } from './units.js';

export const SECTIONS = ['Produce', 'Meat & fish', 'Dairy & eggs', 'Bakery', 'Pantry', 'Spices', 'Frozen', 'Drinks', 'Other'];
export const EMPTY = { ticks: {}, extras: [], staples: {}, sections: {}, same: {}, apart: [], gone: {} };

// First match wins, so exceptions ("garlic powder", "chicken broth") come before the plain words.
const RULES = [
  ['Spices', /^(pepper|garlic salt|onion salt|celery salt)$/],
  ['Produce', /\b(fresh (oregano|coriander|dill|thyme|sage|bay leaf|basil|mint|parsley|rosemary|chili|chilli)|coriander leaf|butter lettuce|red chilli|green chilli|scotch bonnet)\b/],
  ['Pantry', /\b(vinegar|vinaigrette|(avocado|corn|coconut|orange|lemon) oil|tomato puree|pumpkin puree|chocolate|salad dressing|dressing|chip|garlic sauce|pesto|applesauce|starter)\b/],
  ['Bakery', /\b(tortilla|pizza (dough|crust)|lavash)\b/],
  ['Frozen', /\b(frozen|ice cream|ice cube|ice|sorbet)\b/],
  ['Spices', /\b(\w+ powder|\w+ seasoning|(chili|chile|chilli|red pepper) flake|(black|white|cayenne|ground|cracked|szechuan) pepper|peppercorn|seasoning|spice|cumin|paprika|turmeric|cinnamon|nutmeg|allspice|clove powder|ground \w+ seed|cardamom|coriander|caraway|oregano|bay leaf|bay|saffron|sumac|za'?atar|garam masala|(dried|ground) (\w+ )?(basil|thyme|rosemary|parsley|sage|dill|mint|ginger|mustard)|vanilla|msg|fennel seed|sesame seed|poppy seed|mustard seed|italian herb|old bay|star anise)\b/, /^(?!.*(baking|cocoa|cacao|milk|protein|espresso|bouillon) powder).*/],
  ['Pantry', /\b(broth|stock|bouillon|paste|(coconut|condensed|evaporated|almond|oat|soy) milk|coconut cream|peanut butter|almond butter|nut butter|butter bean|(tomato|soy|fish|oyster|hoisin|worcestershire|hot|bbq|barbecue|pasta|marinara|chili|teriyaki|enchilada|cranberry|apple) sauce|canned|(crushed|diced|sun-dried|strained|stewed) tomato|passata|ketchup|sundried tomato|dry \w+ bean|dried|baking (soda|powder)|cocoa|breadcrumb|bread crumb|panko|(bread|rye|ap|almond|\w+) flour|corn syrup|cornmeal|corn starch|cream of tartar|egg noodle|refried bean|pepper jelly|lemonade mix)\b/],
  ['Bakery', /\b(bread|baguette|bun|pita|naan|tortilla|bagel|croissant|brioche|ciabatta|sourdough|english muffin|flatbread|dinner roll|pizza dough)\b/],
  ['Drinks', /\b(wine|beer|vodka|rum|brandy|whiskey|bourbon|cognac|champagne|liqueur|gin|tequila|sake|juice drink|soda water|sparkling water|cola|coffee|espresso|tea)\b/],
  ['Dairy & eggs', /\b(milk|cream|butter|buttermilk|cheese|yogurt|yoghurt|egg|yolk|ghee|creme fraiche|crème fraîche|parmesan|parmigiano|mozzarella|cheddar|feta|ricotta|mascarpone|gruyere|gruyère|pecorino|brie|halloumi|provolone|gouda|half-and-half|half and half|margarine|kefir|paneer)\b/, /^(?!.*(mayonnaise|cream of)).*/],
  ['Meat & fish', /\b(chicken|beef|pork|lamb|turkey|duck|veal|bacon|ham|sausage|chuck roast|swordfish|steak|mince|prosciutto|pancetta|chorizo|salami|pepperoni|rib|brisket|tenderloin|meatball|fish|salmon|tuna|cod|halibut|tilapia|trout|shrimp|prawn|crab|lobster|scallop|mussel|clam|anchovy|squid|venison|meat|drumstick)\b/],
  ['Produce', /\b(onion|garlic|shallot|scallion|leek|potato|carrot|celery|tomato|lettuce|spinach|kale|arugula|cabbage|broccoli|broccolini|cauliflower|zucchini|courgette|squash|pumpkin|cucumber|eggplant|aubergine|pepper|jalapeno|jalapeño|serrano|chili|chile|mushroom|corn|pea|green bean|asparagus|artichoke|beet|radish|turnip|parsnip|fennel|avocado|lemon|lime|orange|apple|banana|berry|strawberry|blueberry|raspberry|cranberry|grape|mango|pineapple|peach|pear|plum|cherry|melon|blackberry|rhubarb|romaine|mesclun|edamame|watermelon|kiwi|pomegranate|fig|herb|parsley|cilantro|basil|thyme|rosemary|mint|dill|chive|sage|tarragon|ginger|lemongrass|sprout|bok choy|chard|okra|salad|greens|yam|tofu)\b/],
  ['Pantry', /\b(flour|cornflour|sugar|sweetener|oil|chickpea|mirin|tamari|pastry|pie crust|cookie|oreo|nutella|pretzel|masa harina|gochujang|kimchi|cocoa powder|cacao|linguine|rigatoni|fettuccine|gnocchi|ramen|food coloring|caramel|bicarbonate|cool whip|tortellini|rice|pasta|spaghetti|penne|macaroni|noodle|lasagna|orzo|couscous|quinoa|oat|lentil|bean|chickpea|tahini|honey|molasses|syrup|jam|jelly|mustard|mayonnaise|salsa|sauce|yeast|cornstarch|starch|gelatin|chocolate|raisin|date|almond|walnut|pecan|cashew|peanut|pistachio|hazelnut|pine nut|nut|seed|olive|caper|pickle|cracker|chip|cereal|salt|citric acid|shortening|lard|cooking spray|nutritional yeast|sprinkle|marshmallow|coconut|polenta|barley|farro|tortilla chip|water|crumb|sriracha|miso)\b/],
  ['Spices', /\b(clove|pepper|flake|extract)\b/],
];

export function sectionFor(name) {
  const text = wordsOf(name).join(' ');
  return RULES.find(([, words, unless]) => words.test(text) && (!unless || unless.test(text)))?.[0] ?? 'Other';
}

// How an ingredient is described rather than what it is.
const DESCRIPTION = new Set(
  'fresh freshly large small medium extra-large jumbo ripe softened melted warm cold hot cooked raw peeled chopped minced diced sliced grated shredded cubed crushed halved quartered trimmed beaten toasted packed heaping cleaned boneless skinless finely thinly roughly coarsely room temperature of'.split(' '),
);
// "boiling water" is water, but "crushed tomatoes" and "shredded cheese" are different to buy.
const KEEP = [/crushed tomato/, /diced tomato/, /shredded cheese/, /sliced (cheese|bread)/, /cooked (rice|chicken|shrimp|ham)/, /chopped tomato/];

function singular(word) {
  if (/(ies)$/.test(word) && word.length > 4) return `${word.slice(0, -3)}y`;
  if (/leaves$/.test(word)) return word.replace(/leaves$/, 'leaf');
  if (word === 'molasses') return word;
  if (/(toes|shes|ches|sses|xes)$/.test(word)) return word.slice(0, -2);
  return /s$/.test(word) && !/(ss|us|is)$/.test(word) ? word.slice(0, -1) : word;
}
const wordsOf = (name) => (name.toLowerCase().match(/[\p{L}'’]+(?:-[\p{L}]+)*/gu) ?? []).map(singular);

/** What makes two lines the same thing to buy: "2 large Eggs" and "egg". */
export function itemKey(name) {
  const words = wordsOf(name.replace(/\bboiling (?=water)/i, ''));
  const all = words.join(' ');
  if (KEEP.some((k) => k.test(all))) return all;
  return words.filter((w) => !DESCRIPTION.has(w)).join(' ') || all;
}

const STAPLES = /^(water|ice|ice cube|(kosher |sea |table |fine |coarse )*salt|(black |ground )*pepper)$/;
export const isStaple = (key, state) => state.staples[key] ?? STAPLES.test(key);

/** Follows "scallion is green onion" answers to the name they ended at. */
function canonical(key, same) {
  for (let i = 0; i < 8 && same[key]; i++) key = same[key];
  return key;
}

/** Adds amounts up by what can be converted: { g: 900, ml: 60, 'n:clove': 9 }. */
function addUp(uses) {
  const total = {};
  const units = {};
  for (const { ingredient, factor } of uses) {
    for (const amount of ingredient.amounts ?? []) {
      if (!(amount.qty > 0)) continue;
      // Buy enough for the top of a range.
      const { kind, value } = baseAmount({ ...amount, qty: amount.max ?? amount.qty }, ingredient.size);
      total[kind] = (total[kind] ?? 0) + value * factor;
      (units[kind] ??= new Set()).add(amount.unit);
    }
  }
  return { total, units };
}

/** Split "salt and pepper" in two, but leave "vegetable or canola oil" whole. */
function named(ingredient) {
  const names = ingredient.names?.length ? ingredient.names : [ingredient.name];
  if (names.length < 2) return names;
  if (/\bor\b/i.test(ingredient.raw)) return [names.join(' or ')];
  return ingredient.amounts?.length ? [ingredient.name] : names;
}

export function buildList(dishes, state) {
  const items = new Map();
  for (const { recipe, servings } of dishes) {
    const factor = servings ? servings / recipe.servings : 1;
    for (const ingredient of recipe.ingredients) {
      for (const name of named(ingredient)) {
        const own = itemKey(name);
        const key = canonical(own, state.same);
        if (!items.has(key)) items.set(key, { key, names: new Map(), uses: [], merged: new Set() });
        const item = items.get(key);
        if (own !== key) item.merged.add(own);
        const list = own === key ? 0 : 1; // prefer the name the others were merged into
        if (!item.names.has(name)) item.names.set(name, list);
        item.uses.push({ recipe, ingredient, factor });
      }
    }
  }
  return [...items.values()].map((item) => finish(item, state));
}

function finish({ key, names, uses, merged }, state) {
  const { total, units } = addUp(uses);
  const name = [...names].sort((a, b) => a[1] - b[1] || a[0].length - b[0].length)[0][0];
  const recipes = [...new Set(uses.map((u) => u.recipe))];
  const sources = recipes.map((recipe) => {
    const own = uses.filter((u) => u.recipe === recipe);
    const sum = addUp(own);
    // A single line keeps its range ("2–3 cloves"); several lines show their sum.
    const text = own.length === 1 ? amountText(own[0].ingredient, own[0].factor) : totalText(sum.total, sum.units);
    return { title: recipe.title, text: text || 'as needed' };
  });
  const bought = state.ticks[key];
  const short = {};
  if (bought) for (const [kind, need] of Object.entries(total)) {
    const missing = need - (bought[kind] ?? 0);
    if (missing > need * 0.001) short[kind] = missing;
  }
  const more = bought ? totalText(short, units) : '';
  return {
    key, name, total, sources, merged: [...merged],
    text: totalText(total, units),
    section: state.sections[key] ?? sectionFor(name),
    staple: isStaple(key, state),
    done: !!bought && !more,
    more,
    recipes: recipes.map((r) => r.id),
    // Deleted for these recipes only, so a new recipe that needs it brings it back.
    gone: recipes.every((r) => state.gone[key]?.includes(r.id)),
  };
}

const SYNONYMS = [
  ['green onion', 'scallion', 'spring onion'], ['cilantro', 'coriander leaf', 'fresh coriander'], ['chickpea', 'garbanzo bean', 'garbanzo'],
  ['powdered sugar', "confectioners' sugar", 'confectioners sugar', 'confectioner’s sugar', 'icing sugar'],
  ['all-purpose flour', 'ap flour', 'plain flour', 'flour'], ['zucchini', 'courgette'], ['eggplant', 'aubergine'],
  ['heavy cream', 'heavy whipping cream', 'whipping cream'], ['cornstarch', 'corn starch', 'cornflour'], ['baking soda', 'bicarbonate of soda'],
  ['yeast', 'instant yeast', 'active dry yeast'], ['shrimp', 'prawn'], ['bell pepper', 'capsicum'], ['arugula', 'rocket'], ['parmesan cheese', 'parmesan', 'parmigiano reggiano'],
  ['sugar', 'granulated sugar', 'white sugar', 'caster sugar'], ['mayonnaise', 'mayo'], ['red pepper flake', 'chili flake', 'chile flake', 'chilli flake'],
];
const QUALIFIER = new Set('extra virgin extra-virgin unsalted salted kosher sea table fine coarse whole plain yellow brown-skinned organic low-sodium reduced-sodium italian flat-leaf curly pure granulated black ground baby english'.split(' '));

/** Pairs of items that may be the same thing under two names. */
export function suggestions(items, state) {
  const found = [];
  const asked = new Set(state.apart);
  items.forEach((a, i) => {
    for (const b of items.slice(i + 1)) {
      if (asked.has(pairId(a.key, b.key))) continue;
      const known = SYNONYMS.some((s) => s.includes(a.key) && s.includes(b.key));
      const [short, long] = a.key.length <= b.key.length ? [a, b] : [b, a];
      const extra = long.key.endsWith(` ${short.key}`) ? long.key.slice(0, -short.key.length - 1).split(' ') : null;
      if (known || extra?.every((w) => QUALIFIER.has(w))) found.push({ from: long, to: short });
    }
  });
  return found;
}
export const pairId = (a, b) => [a, b].sort().join('|');

/** Applies one change. The server does the same, so a tick can show before it is sent. */
export function apply(state, op) {
  switch (op.op) {
    case 'tick':
      if (op.bought) state.ticks[op.key] = op.bought;
      else delete state.ticks[op.key];
      break;
    case 'add':
      if (!state.extras.some((e) => e.id === op.id)) state.extras.push({ id: op.id, text: op.text, section: op.section, done: false });
      break;
    case 'done': {
      const extra = state.extras.find((e) => e.id === op.id);
      if (extra) extra.done = op.on;
      break;
    }
    case 'remove':
      state.extras = state.extras.filter((e) => e.id !== op.id);
      break;
    case 'hide':
      if (op.recipes) state.gone[op.key] = op.recipes;
      else delete state.gone[op.key];
      break;
    case 'staple':
      state.staples[op.key] = op.on;
      break;
    case 'section':
      state.sections[op.key] = op.section;
      break;
    case 'same':
      state.same[op.key] = op.to;
      delete state.same[op.to]; // never let two names point at each other
      break;
    case 'split':
      delete state.same[op.key];
      if (!state.apart.includes(pairId(op.key, op.to))) state.apart.push(pairId(op.key, op.to));
      break;
    case 'clear':
      state.ticks = {};
      state.gone = {};
      state.extras = state.extras.filter((e) => !e.done);
      break;
  }
  return state;
}

/** The list as sections in the order you walk the store, staples last. */
export function bySection(items, extras) {
  const groups = SECTIONS.map((name) => ({
    name,
    items: items.filter((i) => !i.staple && i.section === name).sort((a, b) => a.name.localeCompare(b.name)),
    extras: extras.filter((e) => e.section === name),
  }));
  const staples = items.filter((i) => i.staple).sort((a, b) => a.name.localeCompare(b.name));
  if (staples.length) groups.push({ name: 'Check you have', items: staples, extras: [], check: true });
  return groups.filter((g) => g.items.length || g.extras.length);
}

const line = (item) => [item.more ? `${item.more} more` : item.text, item.name].filter(Boolean).join(' ');

/** What is still to buy, for the PDF: [{ name, lines: [{ text, note }] }]. */
export function exportGroups(groups) {
  return groups
    .map((g) => ({
      name: g.name,
      lines: [
        ...g.items.filter((i) => !i.done).map((i) => ({ text: line(i), note: i.sources.map((s) => (i.sources.length > 1 ? `${s.title} ${s.text}` : s.title)).join(', ') })),
        ...g.extras.filter((e) => !e.done).map((e) => ({ text: e.text, note: '' })),
      ],
    }))
    .filter((g) => g.lines.length);
}

/** One item per line and nothing else, so notes apps turn each line into a tick box. */
export const exportText = (groups) =>
  exportGroups(groups)
    .flatMap((g) => g.lines.map((l) => (g.name === 'Check you have' ? `Check: ${l.text}` : l.text)))
    .join('\n');
