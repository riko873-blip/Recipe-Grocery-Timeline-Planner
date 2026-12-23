import * as api from '#api';
import { apply, EMPTY } from './groceries.js';
import { defaultServe } from './schedule.js';

/** What is in the Add recipe boxes. */
export function emptyPaste() {
  return { url: '', source: '', image: null, title: '', servings: 4, ingredients: '', instructions: '' };
}

export const app = $state({
  ready: false,
  error: '',
  offline: false,
  signedOut: false,
  recipes: [],
  meal: { serve_at: null, items: [], accepted: [] },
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
  app.meal = { ...state.meal, serve_at: state.meal.serve_at ?? app.meal.serve_at ?? defaultServe() };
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
