<script>
  import { app, keepMeal } from './lib/store.svelte.js';
  import { sameMeal } from './lib/meals.js';
  import Icon from './Icon.svelte';

  const from = $derived(app.savedMeals.find((m) => m.id === app.meal.saved_id));
  const unchanged = $derived(!!from && sameMeal(from, app.meal));

  let naming = $state(false);
  let name = $state('');
  let busy = $state(false);
  const taken = $derived(app.savedMeals.find((m) => m.name.toLowerCase() === name.trim().toLowerCase()));

  async function save(title, id) {
    if (!title || busy) return;
    busy = true;
    const saved = await keepMeal(title, id);
    busy = false;
    if (!saved) return;
    naming = false;
    name = '';
  }
</script>

{#if naming}
  <form class="row" onsubmit={(e) => { e.preventDefault(); save(name.trim(), taken?.id); }}>
    <!-- svelte-ignore a11y_autofocus -->
    <label>Name this meal <input bind:value={name} maxlength="80" autocomplete="off" enterkeyhint="done" autofocus /></label>
    <button class="button main" disabled={!name.trim() || busy}>{taken ? `Replace “${taken.name}”` : 'Save'}</button>
    <button type="button" class="button" onclick={() => (naming = false)}>Cancel</button>
  </form>
{:else}
  <div class="row">
    {#if unchanged}
      <span class="saved" role="status"><Icon name="check" />Saved as {from.name}</span>
    {:else}
      {#if from}<button class="button" disabled={busy} onclick={() => save(from.name, from.id)}>Save changes to {from.name}</button>{/if}
      <button class="button" onclick={() => (naming = true)}>{from ? 'Save as a new meal' : 'Save this meal'}</button>
    {/if}
  </div>
{/if}

<style>
  form { align-items: end; }
  label { flex: 0 1 260px; }
  .saved { display: inline-flex; align-items: center; gap: 6px; min-height: 44px; color: var(--leaf-ink); font-weight: 700; }
</style>
