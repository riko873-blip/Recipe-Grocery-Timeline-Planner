// Groups recipes by chef or by style of cooking.

const NONE = { chef: 'No chef yet', style: 'No style yet' };

/** A recipe has one chef, but can have several styles: "Greek, Turkish". */
function values(recipe, field) {
  const text = recipe[field] ?? '';
  return (field === 'style' ? text.split(',') : [text]).map((t) => t.trim()).filter(Boolean);
}

/** [{ key, name, recipes }] by name, ignoring capitals. Recipes without one come last. */
export function groupBy(recipes, field) {
  const groups = new Map();
  for (const recipe of recipes) {
    const found = values(recipe, field);
    for (const name of found.length ? found : ['']) {
      const key = name.toLowerCase();
      if (!groups.has(key)) groups.set(key, { key, name: name || NONE[field], recipes: [] });
      const group = groups.get(key);
      if (!group.recipes.includes(recipe)) group.recipes.push(recipe);
    }
  }
  return [...groups.values()].sort((a, b) => !a.key - !b.key || a.name.localeCompare(b.name));
}

/** The names already in use, to pick from. */
export const labels = (recipes, field) => groupBy(recipes, field).filter((g) => g.key).map((g) => g.name);

/** Whether the steps were read before the app joined up repeated steps and named them properly. */
export const outdated = (recipe) => recipe.steps.length > 0 && recipe.steps.every((s) => s.part == null);
