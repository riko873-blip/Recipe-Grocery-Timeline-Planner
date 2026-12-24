<script>
  import { app, addToMeal, deleteRecipe } from './lib/store.svelte.js';
  import { groupBy } from './lib/recipes.js';
  import { buildPlan, duration } from './lib/schedule.js';

  let asking = $state(null);
  const inSaved = (id) => app.savedMeals.filter((m) => m.items.some((i) => i.recipe_id === id)).map((m) => m.name).join(' and ');
  const inMeal = (id) => app.meal.items.some((i) => i.recipe_id === id);

  const KEY = 'meal-timeline-groups';
  let by = $state(remembered());
  function remembered() {
    try {
      return { chef: false, style: false, ...JSON.parse(localStorage.getItem(KEY)) };
    } catch {
      return { chef: false, style: false };
    }
  }
  function toggle(what) {
    by[what] = !by[what];
    try {
      localStorage.setItem(KEY, JSON.stringify(by));
    } catch {
      // Without storage, the choice lasts until the page is closed.
    }
  }
  const count = (recipes) => `${recipes.length} ${recipes.length === 1 ? 'recipe' : 'recipes'}`;
</script>

{#snippet card(recipe)}
  <li class="card">
    {#if recipe.image}<img src={recipe.image} alt="" loading="lazy" />{/if}
    <div class="about">
      <h2><a href="#recipe-{recipe.id}">{recipe.title}</a></h2>
      <p class="quiet">Serves {recipe.servings} · {duration(buildPlan([{ recipe }]).total)} · {recipe.steps.length} steps</p>
      {#if recipe.chef || recipe.style}<p class="quiet">{[recipe.chef, recipe.style].filter(Boolean).join(' · ')}</p>{/if}
    </div>
    {#if asking === recipe.id}
      <div class="row">
        <span>Delete it for good?{inSaved(recipe.id) ? ` It’s also in ${inSaved(recipe.id)}.` : ''}</span>
        <button class="button danger" onclick={() => deleteRecipe(recipe.id)}>Delete</button>
        <button class="button" onclick={() => (asking = null)}>Keep</button>
      </div>
    {:else}
      <div class="row">
        {#if inMeal(recipe.id)}
          <a class="button" href="#meal">In this meal</a>
        {:else}
          <button class="button" onclick={() => addToMeal(recipe)}>Add to meal</button>
        {/if}
        <a class="button" href="#recipe-{recipe.id}">Edit</a>
        <button class="button danger" onclick={() => (asking = recipe.id)}>Delete</button>
      </div>
    {/if}
  </li>
{/snippet}

{#snippet list(recipes)}
  <ul>{#each recipes as recipe (recipe.id)}{@render card(recipe)}{/each}</ul>
{/snippet}

<div class="stack">
  <div class="row top">
    <h1>Recipes</h1>
    <a class="button main" href="#add">Add a recipe</a>
  </div>
  {#if !app.recipes.length}
    <p class="card">No recipes yet. Paste one in to see its chart.</p>
  {/if}
  {#if app.recipes.length > 1}
    <div class="row" role="group" aria-label="Group recipes by">
      <strong>Group by</strong>
      <button class="button" aria-pressed={by.chef} onclick={() => toggle('chef')}>Chef</button>
      <button class="button" aria-pressed={by.style} onclick={() => toggle('style')}>Style</button>
    </div>
  {/if}
  {#if by.chef || by.style}
    {#each groupBy(app.recipes, by.chef ? 'chef' : 'style') as group (group.key)}
      <details open>
        <summary><h2>{group.name}</h2><span class="quiet">{count(group.recipes)}</span></summary>
        {#if by.chef && by.style}
          {#each groupBy(group.recipes, 'style') as inner (inner.key)}
            <h3>{inner.name}</h3>
            {@render list(inner.recipes)}
          {/each}
        {:else}
          {@render list(group.recipes)}
        {/if}
      </details>
    {/each}
  {:else}
    {@render list(app.recipes)}
  {/if}
</div>

<style>
  .top { justify-content: space-between; }
  ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 12px; }
  li { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; }
  img { width: 88px; height: 88px; object-fit: cover; border-radius: 8px; }
  .about { flex: 1 1 200px; }
  .about h2 a { color: inherit; }
  [aria-pressed='true'] { background: var(--ink); color: #fff; border-color: var(--ink); }
  summary { display: flex; align-items: baseline; gap: 10px; padding: 8px 0; min-height: 44px; cursor: pointer; }
  summary::before { content: '▸'; color: var(--accent); }
  [open] > summary::before { content: '▾'; }
  summary::-webkit-details-marker { display: none; }
  h3 { margin: 12px 0 8px; }
</style>
