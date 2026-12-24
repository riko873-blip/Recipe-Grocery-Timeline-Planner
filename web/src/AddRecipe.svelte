<script>
  import { canPaste, importLink, parseRecipe } from '#api';
  import { app, attempt, emptyPaste } from './lib/store.svelte.js';

  let busy = $state('');
  let problem = $state('');
  const ready = $derived(app.paste.title.trim() && app.paste.instructions.trim() && app.paste.servings > 0);

  async function openLink(event) {
    event.preventDefault();
    busy = 'link';
    problem = '';
    try {
      const found = await importLink(app.paste.url);
      // The boxes keep what was read, so it can be corrected and read again.
      app.paste = { ...emptyPaste(), url: app.paste.url, ...found, servings: found.servings ?? 4 };
      if (!found.instructions) problem = 'The page has ingredients but no instructions I can read. Paste them below.';
      else if (!found.ingredients) problem = 'The page has instructions but no ingredients I can read. Paste them below.';
      else if (!found.title) problem = 'The page has no recipe name. Add one below.';
    } catch (error) {
      problem = error.message;
    }
    busy = '';
    if (!problem) await read();
  }

  async function read(event) {
    event?.preventDefault();
    busy = 'text';
    const { title, servings, ingredients, instructions, source, image, chef, style } = app.paste;
    const parsed = await attempt(() => parseRecipe(ingredients, instructions));
    busy = '';
    if (!parsed) return;
    if (!parsed.steps.length) {
      app.error = 'No cooking steps found in those instructions. Try one step per line.';
      return;
    }
    app.drafts.new = { title: title.trim(), servings, source, image, chef, style, ...parsed };
    location.hash = 'recipe-new';
  }
</script>

<div class="stack">
  <h1>Add a recipe</h1>
  {#if !canPaste}
    <p class="card">Reading new recipes needs the app’s server, which this preview doesn’t have.</p>
  {/if}
  <form class="card link" onsubmit={openLink}>
    <label>
      Recipe link
      <input type="text" inputmode="url" autocapitalize="off" autocomplete="off" spellcheck="false" bind:value={app.paste.url} maxlength="2000" placeholder="https://" aria-describedby="link-problem" />
    </label>
    <button class="button main" disabled={!app.paste.url.trim() || !!busy || !canPaste}>{busy === 'link' ? 'Reading the page…' : 'Get recipe'}</button>
    <p class="problem" id="link-problem" role="alert">{problem}</p>
  </form>
  <h2>Or paste it in</h2>
</div>
<form class="stack paste" onsubmit={read}>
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
    <button class="button main" disabled={!ready || !!busy || !canPaste}>{busy === 'text' ? 'Reading…' : 'Turn into steps'}</button>
    <a class="button" href="#recipes">Cancel</a>
  </div>
</form>

<style>
  .link { display: grid; grid-template-columns: 1fr auto; gap: 8px; align-items: end; max-width: 760px; }
  .problem { grid-column: 1 / -1; color: var(--warn); font-weight: 700; }
  .problem:empty { display: none; }
  .paste { margin-top: 12px; }
  @media (max-width: 480px) { .link { grid-template-columns: 1fr; } }
  .names { display: grid; grid-template-columns: 1fr 110px; gap: 16px; max-width: 640px; }
  .boxes { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 340px), 1fr)); gap: 16px; }
  label span { font-weight: 400; }
</style>
