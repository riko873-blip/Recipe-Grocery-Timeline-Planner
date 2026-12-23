// Stands in for the server in the shareable preview. Changes stay in this browser.
import samples from '../preview-recipes.json';

const KEY = 'meal-timeline-preview-1';
const copy = (x) => JSON.parse(JSON.stringify(x));

function load() {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY));
    if (saved) return saved;
  } catch {
    // Storage may be blocked: start fresh.
  }
  return { recipes: copy(samples.recipes), meal: copy(samples.meal) };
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
export const listRecipes = async () => copy(data.recipes);
export async function saveRecipe(recipe) {
  const saved = { ...copy(recipe), id: recipe.id ?? Math.max(0, ...data.recipes.map((r) => r.id)) + 1 };
  data.recipes = [...data.recipes.filter((r) => r.id !== saved.id), saved];
  store();
  return copy(saved);
}
export async function deleteRecipe(id) {
  data.recipes = data.recipes.filter((r) => r.id !== id);
  data.meal.items = data.meal.items.filter((i) => i.recipe_id !== id);
  store();
}
export const getMeal = async () => copy(data.meal);
export async function saveMeal(meal) {
  data.meal = copy(meal);
  store();
  return copy(meal);
}
export const parseRecipe = noServer;
export const importLink = noServer;
export const parseLine = noServer;
