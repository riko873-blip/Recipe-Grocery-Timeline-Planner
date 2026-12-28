// Stands in for the server in the shareable preview. Changes stay in this browser.
import { applyCook } from './cook.js';
import { withoutRecipe } from './meals.js';
import { apply, EMPTY } from './groceries.js';
import samples from '../preview-recipes.json';

const KEY = 'meal-timeline-preview-1';
const copy = (x) => JSON.parse(JSON.stringify(x));

function load() {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY));
    if (saved) {
      // Samples kept from an earlier preview may lack parts added since.
      const recipes = saved.recipes.map((r) => ({ ...copy(samples.recipes.find((s) => s.id === r.id && s.title === r.title) ?? {}), ...r }));
      return { saved_meals: [], ...saved, recipes, groceries: { ...copy(EMPTY), ...saved.groceries } };
    }
  } catch {
    // Storage may be blocked: start fresh.
  }
  return { recipes: copy(samples.recipes), meal: copy(samples.meal), saved_meals: [], groceries: copy(EMPTY) };
}
const data = load();
function store() {
  try {
    localStorage.setItem(KEY, JSON.stringify(data));
  } catch {
    // The preview still works, it just forgets.
  }
}

const noServer = async () => {
  throw new Error('This preview has no server, so it can’t read new recipe text. The installed app can.');
};

export const canPaste = false;
export const hasLogin = false;
export const signIn = noServer;
export const signOut = noServer;
export const getState = async (since) => (since == null ? { version: 1, ...copy(data) } : { version: 1 });
export async function saveRecipe(recipe) {
  const saved = { ...copy(recipe), id: recipe.id ?? Math.max(0, ...data.recipes.map((r) => r.id)) + 1 };
  data.recipes = [...data.recipes.filter((r) => r.id !== saved.id), saved];
  store();
  return copy(saved);
}
export async function deleteRecipe(id) {
  data.recipes = data.recipes.filter((r) => r.id !== id);
  data.meal.items = data.meal.items.filter((i) => i.recipe_id !== id);
  data.saved_meals = withoutRecipe(data.saved_meals, id);
  store();
}
export async function saveMeal(meal) {
  data.meal = copy(meal);
  store();
  return copy(meal);
}
export async function changeCook(change) {
  applyCook(data.meal, change);
  store();
}
export async function keepMeal(meal) {
  const saved = { ...copy(meal), id: meal.id ?? Math.max(0, ...data.saved_meals.map((m) => m.id)) + 1 };
  data.saved_meals = [...data.saved_meals.filter((m) => m.id !== saved.id), saved];
  store();
  return copy(saved);
}
export async function deleteSavedMeal(id) {
  data.saved_meals = data.saved_meals.filter((m) => m.id !== id);
  store();
}
export async function changeGroceries(changes) {
  changes.forEach((change) => apply(data.groceries, change));
  store();
  return copy(data.groceries);
}
export const groceriesPdf = noServer;
export const parseRecipe = noServer;
export const importLink = noServer;
export const rereadRecipe = noServer;
export const getPicture = noServer;
export const parseLine = noServer;
