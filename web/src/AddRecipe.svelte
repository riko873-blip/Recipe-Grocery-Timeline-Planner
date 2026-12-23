<script>
  import { canPaste, parseRecipe } from '#api';
  import { app, attempt } from './lib/store.svelte.js';

  let busy = $state(false);
  const ready = $derived(app.paste.title.trim() && app.paste.instructions.trim() && app.paste.servings > 0);

  async function read(event) {
    event.preventDefault();
    busy = true;
    const { title, servings, ingredients, instructions } = app.paste;
    const parsed = await attempt(() => parseRecipe(ingredients, instructions));
    busy = false;
    if (!parsed) return;
    if (!parsed.steps.length) {
      app.error = 'No cooking steps found in those instructions. Try one step per line.';
      return;
    }
    app.drafts.new = { title: title.trim(), servings, ...parsed };
    location.hash = 'recipe-new';
  }
</script>

<form class="stack" onsubmit={read}>
  <h1>Add a recipe</h1>
  {#if !canPaste}
    <p class="card">Reading new recipes needs the app’s server, which this preview doesn’t have.</p>
  {/if}
  <div class="names">
    <label>Recipe name <input bind:value={app.paste.title} required maxlength="120" /></label>
    <label>Serves <input type="number" min="1" max="500" step="any" bind:value={app.paste.servings} required /></label>
  </div>
  <div class="boxes">
    <label>
      Ingredients
      <textarea rows="16" bind:value={app.paste.ingredients} aria-describedby="help-i"></textarea>
      <span class="quiet" id="help-i">One ingredient per line. Headings such as “For the sauce:” are fine.</span>
    </label>
    <label>
      Instructions
      <textarea rows="16" bind:value={app.paste.instructions} required aria-describedby="help-s"></textarea>
      <span class="quiet" id="help-s">Paste them as written. You check the steps next.</span>
    </label>
  </div>
  <div class="row">
    <button class="button main" disabled={!ready || busy || !canPaste}>{busy ? 'Reading…' : 'Turn into steps'}</button>
    <a class="button" href="#recipes">Cancel</a>
  </div>
</form>

<style>
  .names { display: grid; grid-template-columns: 1fr 110px; gap: 16px; max-width: 640px; }
  .boxes { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 340px), 1fr)); gap: 16px; }
  label span { font-weight: 400; }
</style>
