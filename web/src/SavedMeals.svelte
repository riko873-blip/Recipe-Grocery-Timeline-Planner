<script>
  import { app, deleteSavedMeal, renameSavedMeal, startMeal } from './lib/store.svelte.js';
  import { buildPlan, duration, mealDishes, parseLocal } from './lib/schedule.js';
  import { cooking } from './lib/cook.js';
  import { sameMeal } from './lib/meals.js';
  import Icon from './Icon.svelte';

  let asking = $state(null); // { id, what: 'use' | 'delete' | 'rename' }
  let name = $state('');
  const ask = (meal, what) => {
    asking = { id: meal.id, what };
    name = meal.name;
  };
  const about = (meal, what) => asking?.id === meal.id && asking.what === what;

  function use(meal, sure = false) {
    const planned = app.meal.items.length > 0 && parseLocal(app.meal.serve_at) > new Date();
    const lost = cooking(app.meal) || !app.savedMeals.some((m) => sameMeal(m, app.meal));
    if (planned && lost && !sure) return ask(meal, 'use');
    asking = null;
    startMeal(meal);
    location.hash = 'meal';
  }
  async function rename(event, meal) {
    event.preventDefault();
    if (!name.trim()) return;
    if (name.trim() === meal.name || (await renameSavedMeal(meal, name.trim())) !== undefined) asking = null;
  }
</script>

<ul>
  {#each app.savedMeals as meal (meal.id)}
    {const dishes = $derived(mealDishes(meal, app.recipes))}
    <li class="card">
      {#if about(meal, 'rename')}
        <form class="row" onsubmit={(e) => rename(e, meal)}>
          <!-- svelte-ignore a11y_autofocus -->
          <label>New name <input bind:value={name} maxlength="80" autocomplete="off" enterkeyhint="done" autofocus /></label>
          <button class="button main" disabled={!name.trim()}>Save</button>
          <button type="button" class="button" onclick={() => (asking = null)}>Cancel</button>
        </form>
      {:else}
        <div>
          <h3>{meal.name}</h3>
          <p>{dishes.map((d) => `${d.recipe.title} (serves ${d.servings})`).join(', ')}</p>
          <p class="quiet">{duration(buildPlan(dishes).total)} in all</p>
        </div>
        {#if about(meal, 'use')}
          <div class="row">
            <span>This replaces the meal you have now{cooking(app.meal) ? ', which you’re cooking' : ', which isn’t saved'}.</span>
            <button class="button danger" onclick={() => use(meal, true)}>Replace it</button>
            <button class="button" onclick={() => (asking = null)}>Keep it</button>
          </div>
        {:else if about(meal, 'delete')}
          <div class="row">
            <span>Delete this saved meal? Its recipes stay.</span>
            <button class="button danger" onclick={() => { deleteSavedMeal(meal.id); asking = null; }}>Delete</button>
            <button class="button" onclick={() => (asking = null)}>Keep</button>
          </div>
        {:else}
          <div class="row">
            <button class="button main" aria-label="Cook {meal.name} again" onclick={() => use(meal)}>Cook this again</button>
            <button class="button" aria-label="Rename {meal.name}" onclick={() => ask(meal, 'rename')}>Rename</button>
            <button class="button icon-button danger" aria-label="Delete {meal.name}" onclick={() => ask(meal, 'delete')}><Icon name="trash" /></button>
          </div>
        {/if}
      {/if}
    </li>
  {/each}
</ul>

<style>
  ul { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 340px), 1fr)); gap: 16px; }
  li { display: grid; gap: 12px; align-content: space-between; }
  label { flex: 1 1 180px; }
  form { align-items: end; }
</style>
