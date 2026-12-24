<script>
  import { app, addToMeal, deleteRecipe } from './lib/store.svelte.js';
  import { buildPlan, duration } from './lib/schedule.js';

  let asking = $state(null);
  const inSaved = (id) => app.savedMeals.filter((m) => m.items.some((i) => i.recipe_id === id)).map((m) => m.name).join(' and ');
  const inMeal = (id) => app.meal.items.some((i) => i.recipe_id === id);
</script>

<div class="stack">
  <div class="row top">
    <h1>Recipes</h1>
    <a class="button main" href="#add">Add a recipe</a>
  </div>
  {#if !app.recipes.length}
    <p class="card">No recipes yet. Paste one in to see its chart.</p>
  {/if}
  <ul>
    {#each app.recipes as recipe (recipe.id)}
      <li class="card">
        {#if recipe.image}<img src={recipe.image} alt="" loading="lazy" />{/if}
        <div class="about">
          <h2><a href="#recipe-{recipe.id}">{recipe.title}</a></h2>
          <p class="quiet">Serves {recipe.servings} · {duration(buildPlan([{ recipe }]).total)} · {recipe.steps.length} steps</p>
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
    {/each}
  </ul>
</div>

<style>
  .top { justify-content: space-between; }
  ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 12px; }
  li { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; }
  img { width: 88px; height: 88px; object-fit: cover; border-radius: 8px; }
  .about { flex: 1 1 200px; }
  h2 a { color: inherit; }
</style>
