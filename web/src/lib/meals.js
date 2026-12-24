// Saved meals: which dishes go together, ready to cook again.

/** Whether a saved meal still matches the one being planned. Order doesn't matter. */
export function sameMeal(saved, meal) {
  const text = (items) =>
    items
      .map((i) => JSON.stringify([i.recipe_id, i.servings, Object.entries(i.early ?? {}).sort()]))
      .sort()
      .join();
  return text(saved.items) === text(meal.items);
}

/** Takes a deleted recipe out of the saved meals. A meal with nothing left goes too. */
export function withoutRecipe(meals, id) {
  return meals.map((m) => ({ ...m, items: m.items.filter((i) => i.recipe_id !== id) })).filter((m) => m.items.length);
}
