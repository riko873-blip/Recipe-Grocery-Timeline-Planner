<script>
  import { canPaste } from '#api';
  import { app, rereadSteps, addToMeal, changeGroceries, saveMeal, setServe } from './lib/store.svelte.js';
  import { at, clock, clockOn, duration, earliestServe, mealPlan, mealDishes, parseLocal, sameDay, servedHot, spreadOut, toLocalText } from './lib/schedule.js';
  import { cooking } from './lib/cook.js';
  import { outdated } from './lib/recipes.js';
  import { screen } from './lib/screen.svelte.js';
  import { tempText } from './lib/units.js';
  import Chart from './Chart.svelte';
  import Icon from './Icon.svelte';
  import PhoneChart from './PhoneChart.svelte';
  import SavedMeals from './SavedMeals.svelte';
  import SaveMeal from './SaveMeal.svelte';
  import StepList from './StepList.svelte';
  import StepPanel from './StepPanel.svelte';

  const serve = $derived(parseLocal(app.meal.serve_at));
  const plan = $derived(mealPlan(app.meal, app.recipes));
  const start = $derived(at(serve, plan.start));
  const others = $derived(app.recipes.filter((r) => !app.meal.items.some((i) => i.recipe_id === r.id)));
  const warnings = $derived(plan.clashes.filter((c) => !app.meal.accepted.includes(c.id)));
  const accepted = $derived(plan.clashes.length - warnings.length);

  let now = $state(new Date());
  $effect(() => {
    const timer = setInterval(() => (now = new Date()), 30000);
    return () => clearInterval(timer);
  });
  const late = $derived(plan.tasks.length > 0 && start < now && !cooking(app.meal));
  const soonest = $derived(earliestServe(plan.total, now));

  let view = $state('chart');

  let picked = $state(null);
  const pickedTask = $derived(plan.tasks.find((t) => t.key === picked));

  // Ticks left from the last time this meal was cooked would hide things to buy.
  const oldTicks = $derived(app.reused && (Object.keys(app.groceries.ticks).length > 0 || Object.keys(app.groceries.gone).length > 0));
  function setServings(item, value) {
    if (!(value > 0 && value <= 500)) return;
    item.servings = value;
    saveMeal();
  }
  function remove(item) {
    app.meal.items = app.meal.items.filter((i) => i !== item);
    saveMeal();
  }
  // "Mix and Grease (Potato Pave)": each dish once, with its first few jobs.
  function jobs(tasks) {
    const dishes = [...new Set(tasks.map((t) => t.recipe))];
    return dishes.map((dish) => {
      const titles = [...new Set(tasks.filter((t) => t.recipe === dish).map((t) => t.step.title))];
      const shown = titles.length > 3 ? [...titles.slice(0, 2), `${titles.length - 2} more`] : titles;
      return `${dish.title} (${listed(shown)})`;
    });
  }
  function temperatures(tasks) {
    const temps = [...new Set(tasks.map((t) => t.step.temp))].sort((a, b) => b - a);
    return temps.map((temp) => `${tempText(temp)} for ${listed([...new Set(tasks.filter((t) => t.step.temp === temp).map((t) => t.recipe.title))])}`);
  }
  // Oven clashes need a decision each. Overlapping hands-on jobs share one notice, opened when wanted.
  let showAll = $state(false);
  const busy = $derived(warnings.filter((c) => c.type === 'hands'));
  const shownWarnings = $derived(warnings.filter((c) => c.type === 'oven' || showAll || busy.length === 1));

  const old = $derived(canPaste && !cooking(app.meal) ? plan.dishes.map((d) => d.recipe).filter(outdated) : []);
  let reading = $state(false);
  async function improve(recipe) {
    reading = true;
    await rereadSteps(recipe);
    reading = false;
  }

  let spread = $state(null); // { before, text } after spreading out, so it can be put back
  function spreadJobs() {
    const dishes = spreadOut(mealDishes($state.snapshot(app.meal), app.recipes));
    if (!dishes) {
      spread = { text: 'These jobs can’t be spread out without starting some of them many hours early.' };
      return;
    }
    const earlies = () => Object.fromEntries(app.meal.items.map((i) => [i.recipe_id, $state.snapshot(i.early)]));
    const before = earlies();
    const from = plan.start;
    setEarlies(Object.fromEntries(dishes.map((d) => [d.recipe.id, d.early])));
    const sooner = from - plan.start;
    const waiting = plan.tasks.filter((t) => servedHot(t) && t.neededAt - t.end >= 10);
    const warm = waiting.length ? ` Keep warm until serving: ${listed(waiting.map((t) => `${t.step.title} (${duration(t.neededAt - t.end)})`))}.` : '';
    spread = { before, text: `You now have one hands-on job at a time.${sooner ? ` Cooking starts ${duration(sooner)} earlier.` : ' The start time stays the same.'}${warm}` };
  }
  function setEarlies(earlies) {
    for (const item of app.meal.items) item.early = earlies[item.recipe_id] ?? item.early;
    saveMeal();
  }
  function listed(words) {
    return words.length < 3 ? words.join(' and ') : `${words.slice(0, -1).join(', ')} and ${words.at(-1)}`;
  }
  const span = (c) => `${clockOn(at(serve, c.start), serve)} to ${clock(at(serve, c.end))}`;
</script>

<div class="stack">
  <h1>
    {#if plan.tasks.length}
      Start {sameDay(start, serve) ? 'at' : ''} {clockOn(start, serve)} to serve {plan.dishes.length > 1 ? `all ${plan.dishes.length} dishes` : plan.dishes[0].recipe.title} at {clock(serve)}
    {:else}
      Plan a meal
    {/if}
  </h1>

  <div class="setup">
    <label class="when">Serve at <input type="datetime-local" value={app.meal.serve_at} onchange={(e) => e.target.value && setServe(e.target.value.slice(0, 16))} /></label>
    {#each app.meal.items as item (item.recipe_id)}
      {const recipe = $derived(app.recipes.find((r) => r.id === item.recipe_id))}
      {#if recipe}
        <div class="dish">
          <a href="#recipe-{recipe.id}">{recipe.title}</a>
          <div class="servings" role="group" aria-label="Servings of {recipe.title}">
            <button class="button icon-button" aria-label="Fewer servings" disabled={item.servings <= 1} onclick={() => setServings(item, item.servings - 1)}><Icon name="minus" /></button>
            <span aria-live="polite">Serves {item.servings}</span>
            <button class="button icon-button" aria-label="More servings" onclick={() => setServings(item, item.servings + 1)}><Icon name="plus" /></button>
            <button class="button icon-button" aria-label="Take {recipe.title} out of the meal" onclick={() => remove(item)}><Icon name="close" /></button>
          </div>
        </div>
      {/if}
    {/each}
    {#if others.length}
      <label class="when">Add a recipe
        <select value="" onchange={(e) => { addToMeal(app.recipes.find((r) => r.id === Number(e.target.value))); e.target.value = ''; }}>
          <option value="">Choose…</option>
          {#each others as recipe (recipe.id)}<option value={recipe.id}>{recipe.title}</option>{/each}
        </select>
      </label>
    {:else if !app.recipes.length}
      <a class="button main" href="#add">Add your first recipe</a>
    {/if}
  </div>

  {#if oldTicks}
    <div class="notice shop">
      <span>Your grocery list still has ticks and deletions from last time. Start a new shop to clear them?</span>
      <button class="button main" onclick={() => { changeGroceries({ op: 'clear' }); app.reused = false; }}>Start a new shop</button>
      <button class="button" onclick={() => (app.reused = false)}>Keep them</button>
    </div>
  {/if}

  {#each old as recipe (recipe.id)}
    <div class="notice shop">
      <span><strong>{recipe.title}</strong> can have clearer steps, with repeats joined up.</span>
      <button class="button" disabled={reading} onclick={() => improve(recipe)}>Improve the steps</button>
    </div>
  {/each}

  {#if plan.tasks.length}
    <div class="row">
      <a class="button main" href="#cook">{cooking(app.meal) ? 'Back to cooking' : 'Start cooking'}</a>
      <SaveMeal />
    </div>
    {#if late}
      <div class="notice warn">
        <Icon name="warn" />
        <span>The start time, {clockOn(start, now)}, has passed. If you start now, you can serve at {clockOn(soonest, now)}.</span>
        <button class="button" onclick={() => setServe(toLocalText(soonest))}>Serve at {clockOn(soonest, now)}</button>
      </div>
    {/if}
    {#if spread}
      <div class="notice shop" role="status">
        <span>{spread.text}</span>
        {#if spread.before}<button class="button" onclick={() => { setEarlies(spread.before); spread = null; }}>Undo</button>{/if}
        <button class="button icon-button" aria-label="Dismiss" onclick={() => (spread = null)}><Icon name="close" /></button>
      </div>
    {/if}
    {#if busy.length && !cooking(app.meal)}
      <div class="notice warn">
        <Icon name="warn" />
        <span><strong>Hands-on jobs overlap {busy.length === 1 ? 'once' : `${busy.length} times`}.</strong> That’s fine with two cooks. On your own, spread them out so there’s one job at a time.</span>
        <button class="button main" onclick={spreadJobs}>Spread them out</button>
        {#if busy.length > 1}<button class="button" aria-expanded={showAll} onclick={() => (showAll = !showAll)}>{showAll ? 'Hide' : 'Show'} them</button>{/if}
      </div>
    {/if}
    {#each shownWarnings as clash, n (clash.id)}
      <div class="notice warn">
        <b class="number">{n + 1}</b>
        <span>
          {#if clash.type === 'oven'}
            <strong>Oven clash, {span(clash)}:</strong> {listed(temperatures(clash.tasks))}.
          {:else}
            <strong>Hands-on jobs overlap, {span(clash)}:</strong> {listed(jobs(clash.tasks))}.
          {/if}
        </span>
        <button class="button" onclick={() => { app.meal.accepted.push(clash.id); saveMeal(); }}>That’s fine</button>
      </div>
    {/each}

    <section class="card plan">
      <div class="bar">
        <div class="key">
          <span><i class="leaf"></i>Ingredient</span>
          <span><i class="hands"></i><Icon name="hands" size={15} />Hands-on</span>
          <span><i class="oven"></i><Icon name="oven" size={15} />Oven</span>
          <span><i class="wait"></i><Icon name="wait" size={15} />Hands-off</span>
          <span>~ estimated time, tap to change</span>
        </div>
        <div class="row" role="group" aria-label="View">
          <button class="button" aria-pressed={view === 'chart'} onclick={() => (view = 'chart')}>Chart</button>
          <button class="button" aria-pressed={view === 'list'} onclick={() => (view = 'list')}>List</button>
        </div>
      </div>
      {#if view === 'chart'}
        {#if screen.narrow}
          <PhoneChart {plan} {serve} warnings={shownWarnings} onpick={(t) => (picked = t.key)} />
        {:else}
          <Chart {plan} {serve} warnings={shownWarnings} onpick={(t) => (picked = t.key)} />
        {/if}
      {:else}
        <StepList {plan} {serve} onpick={(t) => (picked = t.key)} />
      {/if}
      <div class="total">
        <strong>Total time: {duration(plan.total)}</strong>
        <span class="quiet">Hands-on: {duration(plan.handsOn)}</span>
      </div>
    </section>
    {#if accepted}
      <p class="quiet">
        {accepted} {accepted === 1 ? 'clash' : 'clashes'} you said {accepted === 1 ? 'is' : 'are'} fine.
        <button class="link" onclick={() => { app.meal.accepted = []; saveMeal(); }}>Show again</button>
      </p>
    {/if}
  {:else if app.recipes.length}
    <p class="card">Choose a recipe above to start the chart{app.savedMeals.length ? ', or bring back a saved meal' : ''}.</p>
    {#if app.savedMeals.length}<h2>Saved meals</h2><SavedMeals />{/if}
  {/if}
</div>

{#if pickedTask}
  <StepPanel task={pickedTask} {serve} onclose={() => (picked = null)} />
{/if}

<style>
  .setup { display: flex; flex-wrap: wrap; gap: 12px; align-items: end; }
  .when { flex: 0 1 230px; }
  .dish { background: var(--card); border: 1px solid var(--line); border-radius: var(--radius); padding: 6px 6px 6px 12px; display: grid; }
  .dish a { color: inherit; font-weight: 700; }
  .servings { display: flex; align-items: center; gap: 6px; }
  .servings span { min-width: 70px; text-align: center; font-variant-numeric: tabular-nums; }
  @media (max-width: 640px) {
    .when { flex: 1 1 100%; }
    .dish { flex: 1 1 100%; grid-template-columns: 1fr auto; align-items: center; gap: 8px; }
    .dish .servings span { min-width: 0; font-size: 0.9rem; }
    .key { font-size: 0.82rem; gap: 2px 12px; }
  }
  .notice { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; padding: 8px 8px 8px 14px; border-radius: var(--radius); }
  .notice span { flex: 1 1 260px; }
  .shop { background: var(--leaf); }
  .warn { background: var(--warn-bg); }
  .warn > :global(svg) { color: var(--warn); }
  .number { min-width: 24px; line-height: 24px; border-radius: 12px; text-align: center; background: var(--warn); color: #fff; font-size: 0.85rem; }
  .plan { padding: 12px; background: var(--paper); display: grid; gap: 12px; }
  .bar { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 8px 16px; align-items: center; }
  .key { display: flex; flex-wrap: wrap; gap: 4px 16px; font-size: 0.88rem; color: var(--quiet); }
  .key span { display: inline-flex; align-items: center; gap: 5px; }
  i { width: 16px; height: 14px; border-radius: 4px; }
  .leaf { background: var(--leaf); outline: 1px solid var(--leaf-edge); }
  .hands { background: var(--hands); }
  .oven { background: var(--oven); }
  .wait { background: var(--wait); }
  [aria-pressed='true'] { background: var(--ink); color: #fff; border-color: var(--ink); }
  .total { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 4px 16px; padding: 10px 14px; background: var(--card); border: 1px solid var(--line); border-radius: var(--radius); }
  .link { border: 0; background: none; padding: 10px 4px; color: var(--accent); text-decoration: underline; cursor: pointer; justify-self: start; }
</style>
