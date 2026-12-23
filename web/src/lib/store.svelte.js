import * as api from '#api';
import { defaultServe } from './schedule.js';

/** What is in the Add recipe boxes. */
export function emptyPaste() {
  return { url: '', source: '', title: '', servings: 4, ingredients: '', instructions: '' };
}

export const app = $state({
  ready: false,
  error: '',
  recipes: [],
  meal: { serve_at: null, items: [], accepted: [] },
  paste: emptyPaste(),
  drafts: {}, // unsaved edits by recipe id, so changing screens loses nothing
});

/** Runs a server call, showing any failure. Returns undefined if it failed. */
export async function attempt(work) {
  try {
    const result = await work();
    app.error = '';
    return result ?? null;
  } catch (error) {
    app.error = error.message;
    return undefined;
  }
}

export async function load() {
  await attempt(async () => {
    const [recipes, meal] = await Promise.all([api.listRecipes(), api.getMeal()]);
    app.recipes = recipes;
    app.meal = { ...meal, serve_at: meal.serve_at ?? defaultServe() };
    app.ready = true;
  });
}

// Saves run one after another, so quick taps can't arrive out of order.
let queue = Promise.resolve();
const inOrder = (work) => (queue = queue.then(() => attempt(work)));

export const saveMeal = () => {
  const meal = $state.snapshot(app.meal);
  return inOrder(() => api.saveMeal(meal));
};

export function saveRecipe(recipe) {
  const plain = $state.snapshot(recipe);
  return inOrder(async () => {
    const saved = await api.saveRecipe(plain);
    app.recipes = [...app.recipes.filter((r) => r.id !== saved.id), saved].sort((a, b) => a.title.localeCompare(b.title));
    return saved;
  });
}

export function deleteRecipe(id) {
  return inOrder(async () => {
    await api.deleteRecipe(id);
    app.recipes = app.recipes.filter((r) => r.id !== id);
    app.meal.items = app.meal.items.filter((i) => i.recipe_id !== id);
    delete app.drafts[id];
  });
}

export function addToMeal(recipe) {
  if (app.meal.items.some((i) => i.recipe_id === recipe.id)) return;
  app.meal.items.push({ recipe_id: recipe.id, servings: recipe.servings, early: {} });
  saveMeal();
}
