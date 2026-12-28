<script>
  import { untrack } from 'svelte';
  import { canPaste, getPicture, parseLine } from '#api';
  import { app, addToMeal, attempt, emptyPaste, rereadSteps, saveRecipe } from './lib/store.svelte.js';
  import { labels, outdated } from './lib/recipes.js';
  import { screen } from './lib/screen.svelte.js';
  import { buildPlan, duration } from './lib/schedule.js';
  import Chart from './Chart.svelte';
  import PhoneChart from './PhoneChart.svelte';
  import Icon from './Icon.svelte';

  let { source } = $props();
  const key = untrack(() => source.id ?? 'new');
  // Edits live in the store until saved, so looking at another screen is safe.
  untrack(() => { app.drafts[key] ??= $state.snapshot(source); });
  const draft = $derived(app.drafts[key]);

  const plan = $derived(buildPlan([{ recipe: { ...draft, id: draft.id ?? 0 } }]));
  const usedIds = $derived(new Set(draft.steps.flatMap((s) => s.ingredients)));
  const loose = $derived(draft.ingredients.filter((i) => !usedIds.has(i.id)));
  const guesses = $derived(draft.steps.filter((s) => s.estimated).length);
  const valid = $derived(
    draft.title.trim() && draft.servings > 0 && draft.steps.length > 0 && draft.steps.every((s) => s.title.trim() && s.minutes >= 1),
  );

  const nameOf = (id) => draft.ingredients.find((i) => i.id === id)?.name;
  const newId = (list, letter) => `${letter}${Math.max(0, ...list.map((x) => Number(x.id.slice(1)) || 0)) + 1}`;

  function use(step, id) {
    if (id && !step.ingredients.includes(id)) step.ingredients.push(id);
  }
  function addStep(index) {
    const after = draft.steps[index];
    const step = { id: newId(draft.steps, 's'), title: 'New step', text: '', kind: 'hands', minutes: 5, estimated: false, temp: null, preheat: false, ingredients: [], feeds: after.feeds, part: after.part };
    after.feeds = step.id;
    draft.steps.splice(index + 1, 0, step);
  }
  function removeStep(index) {
    const [gone] = draft.steps.splice(index, 1);
    for (const step of draft.steps) if (step.feeds === gone.id) step.feeds = gone.feeds;
  }
  /** Folds a step into the one it leads to. */
  function joinNext(index) {
    const step = draft.steps[index];
    const next = draft.steps.find((s) => s.id === step.feeds);
    next.text = [step.text, next.text].filter(Boolean).join(' ');
    next.minutes += step.minutes;
    next.estimated ||= step.estimated;
    next.ingredients = [...new Set([...step.ingredients, ...next.ingredients])];
    removeStep(index);
  }
  async function rewrite(ingredient, text) {
    if (!text.trim() || text === ingredient.raw) return;
    const parsed = await attempt(() => parseLine(text));
    if (parsed) Object.assign(ingredient, parsed);
  }
  async function addIngredient(event) {
    event.preventDefault();
    const field = event.target.elements.line;
    const parsed = await attempt(() => parseLine(field.value));
    if (!parsed) return;
    draft.ingredients.push({ id: newId(draft.ingredients, 'i'), section: '', ...parsed });
    field.value = '';
  }
  function removeIngredient(id) {
    draft.ingredients = draft.ingredients.filter((i) => i.id !== id);
    for (const step of draft.steps) step.ingredients = step.ingredients.filter((i) => i !== id);
  }
  let fetching = $state(false);
  async function findPicture() {
    fetching = true;
    const found = await attempt(() => getPicture(draft.source));
    fetching = false;
    if (found && app.drafts[key]) app.drafts[key].image = found.image;
  }
  const jump = (t) => document.getElementById(`step-${t.step.id}`)?.scrollIntoView({ block: 'center' });
  async function readAgain() {
    fetching = true;
    await rereadSteps(source);
    fetching = false;
  }
  async function save() {
    const isNew = !draft.id;
    const saved = await saveRecipe(draft);
    if (!saved) return;
    delete app.drafts[key];
    if (isNew) {
      app.paste = emptyPaste();
      addToMeal(saved);
    }
    location.hash = isNew || app.meal.items.some((i) => i.recipe_id === saved.id) ? 'meal' : 'recipes';
  }
  function cancel() {
    delete app.drafts[key];
    location.hash = draft?.id ? 'recipes' : 'add';
  }
</script>

{#if draft}
<div class="stack">
  <div>
    <h1>{draft.id ? 'Edit recipe' : 'Check the recipe'}</h1>
    <p class="quiet">
      {draft.steps.length} steps, {duration(plan.total)} in all.
      {guesses ? `${guesses} ${guesses === 1 ? 'time is' : 'times are'} estimated, marked with ~.` : 'All times are set.'}
    </p>
    {#if draft.source}<p><a href={draft.source} target="_blank" rel="noreferrer">Original recipe at {new URL(draft.source).hostname.replace(/^www\./, '')}</a></p>{/if}
  </div>
  {#if draft.image}
    <div class="picture">
      <img src={draft.image} alt="" />
      <button class="button" onclick={() => (draft.image = '')}>Remove picture</button>
    </div>
  {:else if draft.source && canPaste}
    <div><button class="button" disabled={fetching} onclick={findPicture}>{fetching ? 'Getting the picture…' : 'Get the picture from the website'}</button></div>
  {/if}
  <div class="names">
    <label>Recipe name <input bind:value={draft.title} maxlength="120" /></label>
    <label>Serves <input type="number" min="1" max="500" step="any" bind:value={draft.servings} /></label>
  </div>
  <div class="labels">
    <label>Chef or website <input bind:value={draft.chef} maxlength="80" autocomplete="off" list="chefs" /></label>
    <label>Style <input bind:value={draft.style} maxlength="80" autocomplete="off" list="styles" placeholder="Italian, for example" aria-describedby="help-style" /><span class="quiet" id="help-style">For more than one, put commas between.</span></label>
    <datalist id="chefs">{#each labels(app.recipes, 'chef') as name (name)}<option value={name}></option>{/each}</datalist>
    <datalist id="styles">{#each labels(app.recipes, 'style') as name (name)}<option value={name}></option>{/each}</datalist>
  </div>

  {#if draft.id && canPaste && outdated(draft)}
    <div class="notice">
      <span>These steps were read by an earlier version, which repeated some and gave others vague names. Reading them again fixes that. You check them before anything is saved.</span>
      <button class="button main" disabled={fetching} onclick={readAgain}>{fetching ? 'Reading…' : 'Improve the steps'}</button>
    </div>
  {:else if source.id && outdated(source)}
    <p class="notice">These are the improved steps. Check them, then save. Any steps you renamed or split yourself are back to the recipe’s own wording.</p>
  {/if}

  {#if screen.narrow}
    <PhoneChart {plan} onpick={jump} />
  {:else}
    <section class="card"><Chart {plan} onpick={jump} /></section>
  {/if}

  {#if loose.length}
    <section class="card stack todo">
      <h2>{loose.length === 1 ? 'One ingredient isn’t' : `${loose.length} ingredients aren’t`} in a step yet</h2>
      {#each loose as ingredient (ingredient.id)}
        <label>{ingredient.raw}
          <select value="" onchange={(e) => use(draft.steps.find((s) => s.id === e.target.value), ingredient.id)}>
            <option value="">Choose the step that uses it…</option>
            {#each draft.steps as step, n (step.id)}<option value={step.id}>{n + 1}. {step.title}</option>{/each}
          </select>
        </label>
      {/each}
    </section>
  {/if}

  <h2>Steps</h2>
  <ol>
    {#each draft.steps as step, n (step.id)}
      <li class="card {step.kind}" id="step-{step.id}">
        <div class="fields">
          <label class="wide">Step {n + 1}{step.part ? `, ${step.part}` : ''} <input bind:value={step.title} maxlength="80" /></label>
          <label>{step.estimated ? '~ Minutes (estimate)' : 'Minutes'}
            <input type="number" inputmode="numeric" min="1" max="10080" value={step.minutes}
              onchange={(e) => { step.minutes = Math.min(10080, Math.max(1, Math.round(Number(e.target.value)) || 1)); step.estimated = false; e.target.value = step.minutes; }} />
          </label>
          <label>Type
            <select bind:value={step.kind} onchange={() => { if (step.kind !== 'oven') { step.temp = null; step.preheat = false; } }}>
              <option value="hands">Hands-on</option><option value="oven">Oven</option><option value="wait">Hands-off</option>
            </select>
          </label>
          {#if step.kind === 'oven'}
            <label>Oven °F <input type="number" inputmode="numeric" min="100" max="600" value={step.temp} onchange={(e) => (step.temp = Math.round(Number(e.target.value)) || null)} /></label>
          {/if}
          <label>Then
            <select value={step.feeds ?? ''} onchange={(e) => (step.feeds = e.target.value || null)}>
              {#each draft.steps.slice(n + 1) as later, k (later.id)}<option value={later.id}>{n + k + 2}. {later.title}</option>{/each}
              <option value="">Serve</option>
            </select>
          </label>
        </div>
        <textarea rows="2" bind:value={step.text} aria-label="What to do in step {n + 1}"></textarea>
        <div class="row">
          {#each step.ingredients as id (id)}
            <button class="chip" onclick={() => (step.ingredients = step.ingredients.filter((i) => i !== id))} aria-label="Take {nameOf(id)} out of this step">{nameOf(id)} <Icon name="close" size={14} /></button>
          {/each}
          <select class="pick" value="" aria-label="Add an ingredient to step {n + 1}" onchange={(e) => { use(step, e.target.value); e.target.value = ''; }}>
            <option value="">Add ingredient…</option>
            {#each draft.ingredients.filter((i) => !step.ingredients.includes(i.id)) as i (i.id)}<option value={i.id}>{i.name}</option>{/each}
          </select>
        </div>
        <div class="row">
          <button class="button" onclick={() => addStep(n)}>Add step after</button>
          {#if step.feeds}<button class="button" onclick={() => joinNext(n)}>Join with next</button>{/if}
          <button class="button danger" disabled={draft.steps.length === 1} onclick={() => removeStep(n)}>Delete step</button>
        </div>
      </li>
    {/each}
  </ol>

  <h2>Ingredients</h2>
  <ul>
    {#each draft.ingredients as ingredient (ingredient.id)}
      <li>
        <input value={ingredient.raw} aria-label="Ingredient" disabled={!canPaste} onchange={(e) => rewrite(ingredient, e.target.value)} />
        <button class="button icon-button" aria-label="Delete {ingredient.name}" onclick={() => removeIngredient(ingredient.id)}><Icon name="close" /></button>
      </li>
    {/each}
  </ul>
  {#if canPaste}
    <form class="add" onsubmit={addIngredient}>
      <label>Another ingredient <input name="line" required maxlength="500" /></label>
      <button class="button">Add</button>
    </form>
  {/if}

  <div class="save">
    <button class="button main" disabled={!valid} onclick={save}>{draft.id ? 'Save recipe' : 'Save and add to meal'}</button>
    <button class="button" onclick={cancel}>{draft.id ? 'Discard changes' : 'Back to pasting'}</button>
  </div>
</div>
{/if}

<style>
  .picture { display: flex; flex-wrap: wrap; align-items: end; gap: 12px; }
  .picture img { width: min(100%, 420px); aspect-ratio: 3 / 2; object-fit: cover; border-radius: var(--radius); }
  .notice { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; padding: 12px 14px; border-radius: var(--radius); background: var(--leaf); }
  .notice span { flex: 1 1 260px; }
  .names { display: grid; grid-template-columns: 1fr 110px; gap: 16px; max-width: 640px; }
  .labels { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 220px), 1fr)); gap: 16px; align-items: start; max-width: 640px; }
  .labels span { font-weight: 400; }
  ol, ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 12px; }
  ol > li { display: grid; gap: 10px; border-top: 5px solid var(--hands); scroll-margin: 20px; }
  ol > li.oven { border-top-color: var(--oven); }
  ol > li.wait { border-top-color: #e0a030; }
  .fields { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 10px; }
  .wide { grid-column: span 2; }
  .chip { display: inline-flex; align-items: center; gap: 6px; min-height: 44px; padding: 4px 12px; border: 0; border-radius: 8px; background: var(--leaf); color: var(--leaf-ink); cursor: pointer; }
  .pick { width: auto; }
  .todo { border-color: var(--warn); }
  .todo label { max-width: 520px; }
  ul { gap: 8px; max-width: 640px; }
  ul li { display: grid; grid-template-columns: 1fr 44px; gap: 8px; }
  .add { display: flex; gap: 8px; align-items: end; max-width: 640px; }
  .add label { flex: 1; }
  .save { position: sticky; bottom: 0; display: flex; flex-wrap: wrap; gap: 8px; padding: 12px 0; background: var(--paper); border-top: 1px solid var(--line); z-index: 5; }
</style>
