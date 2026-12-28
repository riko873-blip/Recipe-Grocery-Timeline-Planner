import * as api from '#api';
import { applyCook, emptyCook, moveServe } from './cook.js';
import { withoutRecipe } from './meals.js';
import { outdated } from './recipes.js';
import { apply, EMPTY } from './groceries.js';
import { defaultServe, parseLocal } from './schedule.js';

/** What is in the Add recipe boxes. */
export function emptyPaste() {
  return { url: '', source: '', image: null, chef: '', style: '', title: '', servings: 4, ingredients: '', instructions: '' };
}

export const app = $state({
  ready: false,
  error: '',
  offline: false,
  signedOut: false,
  recipes: [],
  meal: { serve_at: null, items: [], accepted: [], saved_id: null, cook: emptyCook() },
  savedMeals: [],
  reused: false, // a saved meal was just brought back, so old grocery ticks may be in the way
  groceries: structuredClone(EMPTY),
  unsent: loadUnsent(), // grocery changes the server doesn't have yet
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
    if (error.status === 401) app.signedOut = true;
    else app.error = error.message;
    return undefined;
  }
}

// --- staying in step with the server ---------------------------------------

const EVERY = 3000;
let version = null;
let saving = 0;
let savesMade = 0;

async function refresh() {
  const made = savesMade;
  const state = await api.getState(version);
  // Something was changed here meanwhile: this answer may be older than the screen.
  if (saving || made !== savesMade) return;
  version = state.version;
  if (!state.recipes) return;
  app.recipes = state.recipes;
  app.meal = { saved_id: null, cook: emptyCook(), ...state.meal, serve_at: state.meal.serve_at ?? app.meal.serve_at ?? defaultServe() };
  app.savedMeals = state.saved_meals;
  setGroceries(state.groceries);
}

export async function load() {
  await attempt(async () => {
    await refresh();
    app.ready = true;
  });
}

export async function signIn(password) {
  await api.signIn(password);
  version = null;
  app.signedOut = false;
  app.error = '';
  await load();
}

export async function signOut() {
  // Anything still waiting here can't be sent once this phone is signed out.
  if (app.unsent.length) await attempt(sendGroceries);
  if (app.unsent.length || app.signedOut) return;
  if ((await attempt(api.signOut)) !== undefined) app.signedOut = true;
}

/** Looks for changes made on the other phone, and sends any still waiting here. */
export function keepInStep() {
  let stopped = false;
  let timer;
  async function turn() {
    clearTimeout(timer);
    if (app.ready && !app.signedOut && !document.hidden) {
      try {
        if (app.unsent.length) await sendGroceries();
        else await refresh();
        app.offline = false;
      } catch (error) {
        app.offline = !!error.offline;
        if (error.status === 401) app.signedOut = true;
      }
    }
    clearTimeout(timer);
    if (!stopped) timer = setTimeout(turn, EVERY);
  }
  turn();
  document.addEventListener('visibilitychange', turn);
  window.addEventListener('online', turn);
  return () => {
    stopped = true;
    clearTimeout(timer);
    document.removeEventListener('visibilitychange', turn);
    window.removeEventListener('online', turn);
  };
}

// Saves run one after another, so quick taps can't arrive out of order.
let queue = Promise.resolve();
function inOrder(work) {
  saving++;
  savesMade++;
  return (queue = queue.then(() => attempt(work)).finally(() => saving--));
}

// --- recipes and the meal ---------------------------------------------------

export const saveMeal = () => {
  const meal = $state.snapshot(app.meal);
  return inOrder(() => api.saveMeal(meal));
};

export function saveRecipe(recipe) {
  const plain = $state.snapshot(recipe);
  return inOrder(async () => {
    const saved = await api.saveRecipe(plain);
    // The server drops what the meal noted about the old steps. So does this screen, until it next looks.
    const before = app.recipes.find((r) => r.id === saved.id);
    const item = app.meal.items.find((i) => i.recipe_id === saved.id);
    if (item && before && outdated(before) && !outdated(saved)) item.early = {};
    app.recipes = [...app.recipes.filter((r) => r.id !== saved.id), saved].sort((a, b) => a.title.localeCompare(b.title));
    return saved;
  });
}

/** Reads a saved recipe's steps again and opens them for checking. Nothing changes until they're saved. */
export async function rereadSteps(recipe) {
  const found = await attempt(() => api.rereadRecipe(recipe.id));
  if (!found) return;
  app.drafts[recipe.id] = { ...$state.snapshot(app.drafts[recipe.id] ?? recipe), steps: found.steps };
  location.hash = `recipe-${recipe.id}`;
}

export function deleteRecipe(id) {
  return inOrder(async () => {
    await api.deleteRecipe(id);
    app.recipes = app.recipes.filter((r) => r.id !== id);
    app.meal.items = app.meal.items.filter((i) => i.recipe_id !== id);
    app.savedMeals = withoutRecipe(app.savedMeals, id);
    delete app.drafts[id];
  });
}

export function addToMeal(recipe) {
  if (app.meal.items.some((i) => i.recipe_id === recipe.id)) return;
  app.meal.items.push({ recipe_id: recipe.id, servings: recipe.servings, early: {} });
  saveMeal();
}

/** Replaces the current meal: with nothing, or with a saved one. */
export function startMeal(saved) {
  const { items = [], accepted = [], id = null } = saved ? $state.snapshot(saved) : {};
  const ahead = !!app.meal.serve_at && parseLocal(app.meal.serve_at) > new Date();
  app.meal = { serve_at: saved && ahead ? app.meal.serve_at : defaultServe(), items, accepted, saved_id: id, cook: emptyCook() };
  app.reused = !!saved;
  return saveMeal();
}

/** Changes the serving time, without losing track of a meal that is being cooked. */
export function setServe(text) {
  const change = moveServe(app.meal, app.recipes, text, new Date());
  if (change) return changeCook(change);
  app.meal.serve_at = text;
  app.meal.cook = emptyCook();
  return saveMeal();
}

/** Ticks and delays from the cooking view, sent one by one so two people can cook together. */
export function changeCook(change) {
  applyCook(app.meal, change);
  return inOrder(async () => {
    try {
      await api.changeCook(change);
    } catch (error) {
      version = null; // go back to what the server has
      throw error;
    }
  });
}

/** Saves the current meal under a name, over the saved meal `id` if given. */
export function keepMeal(name, id) {
  const { items, accepted } = $state.snapshot(app.meal);
  return inOrder(async () => {
    const saved = await api.keepMeal({ id, name, items, accepted });
    showSaved(saved);
    app.meal.saved_id = saved.id;
    await api.saveMeal($state.snapshot(app.meal));
    return saved;
  });
}

export function renameSavedMeal(meal, name) {
  const plain = { ...$state.snapshot(meal), name };
  return inOrder(async () => showSaved(await api.keepMeal(plain)));
}

function showSaved(saved) {
  app.savedMeals = [...app.savedMeals.filter((m) => m.id !== saved.id), saved].sort((a, b) => a.name.localeCompare(b.name));
}

export function deleteSavedMeal(id) {
  return inOrder(async () => {
    await api.deleteSavedMeal(id);
    app.savedMeals = app.savedMeals.filter((m) => m.id !== id);
  });
}

// --- groceries --------------------------------------------------------------

const UNSENT = 'meal-timeline-unsent';

function loadUnsent() {
  try {
    return JSON.parse(localStorage.getItem(UNSENT)) ?? [];
  } catch {
    return [];
  }
}
function keepUnsent() {
  try {
    localStorage.setItem(UNSENT, JSON.stringify(app.unsent));
  } catch {
    // Without storage, unsent ticks last as long as the page is open.
  }
}

/** The server's list with this phone's unsent changes on top. */
function setGroceries(state) {
  app.groceries = $state.snapshot(app.unsent).reduce(apply, structuredClone(state));
}

/** Changes the list on screen at once, then tells the server when it can. */
export function changeGroceries(change) {
  savesMade++;
  apply(app.groceries, change);
  app.unsent.push(change);
  keepUnsent();
  sendGroceries().then(() => (app.offline = false), (error) => {
    app.offline = !!error.offline;
    if (error.status === 401) app.signedOut = true;
  });
}

let sending = null;
function sendGroceries() {
  sending ??= (async () => {
    while (app.unsent.length) {
      const batch = $state.snapshot(app.unsent);
      let state;
      try {
        state = await api.changeGroceries(batch);
      } catch (error) {
        if (error.offline || error.status === 401 || error.status >= 500) throw error;
        // The server will never take these, so holding on to them would block the rest.
        app.error = `A grocery change couldn’t be saved: ${error.message}`;
      }
      app.unsent.splice(0, batch.length);
      keepUnsent();
      savesMade++;
      if (state) setGroceries(state);
      else version = null;
    }
  })().finally(() => (sending = null));
  return sending;
}
