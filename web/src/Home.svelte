<script>
  import { app, addToMeal, startMeal } from './lib/store.svelte.js';
  import { at, buildPlan, clock, clockOn, duration, mealDishes, mealPlan, parseLocal } from './lib/schedule.js';
  import { cookState, cooking } from './lib/cook.js';
  import { dayText, progress } from './lib/home.js';
  import { bySection, buildList } from './lib/groceries.js';
  import Icon from './Icon.svelte';
  import MealStrip from './MealStrip.svelte';
  import SavedMeals from './SavedMeals.svelte';

  const LINES = 6; // groceries shown here
  const TILES = 6; // recipes shown here

  let now = $state(new Date());
  $effect(() => {
    const timer = setInterval(() => (now = new Date()), 15000);
    return () => clearInterval(timer);
  });

  const serve = $derived(parseLocal(app.meal.serve_at));
  const dishes = $derived(mealDishes(app.meal, app.recipes));
  const plan = $derived(mealPlan(app.meal, app.recipes));
  const status = $derived(progress(plan, serve, now));
  // Once steps are being ticked off, those say what is on now, not the clock.
  const live = $derived(cooking(app.meal) ? cookState(app.meal, app.recipes, now) : null);
  const current = $derived(live ? live.now : status.current);
  const next = $derived(live ? live.next.filter((t) => t.start === live.next[0].start) : status.next);
  const start = $derived(at(serve, plan.start));
  const names = $derived(listed(dishes.map((d) => d.recipe.title)));

  const groups = $derived(bySection(buildList(dishes, app.groceries).filter((i) => !i.gone), app.groceries.extras).filter((g) => !g.check));
  const toBuy = $derived(groups.flatMap((g) => [...g.items, ...g.extras]));
  const left = $derived(toBuy.filter((i) => !i.done));

  // The newest recipes have the highest ids.
  const newest = $derived([...app.recipes].sort((a, b) => b.id - a.id).slice(0, TILES));
  const inMeal = (id) => app.meal.items.some((i) => i.recipe_id === id);

  function listed(words) {
    return words.length < 3 ? words.join(' and ') : `${words.slice(0, -1).join(', ')} and ${words.at(-1)}`;
  }
  const job = (task) => (dishes.length > 1 ? `${task.step.title} (${task.recipe.title})` : task.step.title);

  function add(recipe) {
    // A recipe added after a meal is over starts the next one.
    if (dishes.length && status.stage === 'over') startMeal();
    addToMeal(recipe);
  }
</script>

<div class="home">
  <section class="card meal">
    {#if !dishes.length}
      <h1>What are you cooking?</h1>
      {#if app.recipes.length}
        <p>Add a recipe below, or plan the whole meal on the chart.</p>
        <div class="row"><a class="button main" href="#meal">Plan a meal</a></div>
      {:else}
        <p>Add recipes from a link or by pasting them in. The app works out when to start each step so everything is ready together.</p>
        <div class="row"><a class="button main" href="#add">Add your first recipe</a></div>
      {/if}
    {:else if status.stage === 'over'}
      <h1>What are you cooking next?</h1>
      <p>Your last meal was {names}, served {dayText(serve, now)} at {clock(serve)}.</p>
      <div class="row">
        <button class="button main" onclick={() => startMeal()}>Start a new meal</button>
        <a class="button" href="#meal">Open the last one</a>
      </div>
    {:else}
      <div class="head">
        <div>
          <h1>{names}</h1>
          <p class="when">
            {#if status.stage === 'before'}
              Start cooking <strong>{dayText(start, now)} at {clock(start)}</strong> to serve at <strong>{clockOn(serve, start)}</strong>.
            {:else if status.stage === 'cooking'}
              Serving at <strong>{clockOn(serve, now)}</strong>, in {duration(Math.ceil(-status.minutes))}.
            {:else}
              Served at <strong>{clock(serve)}</strong>. Enjoy your meal.
            {/if}
          </p>
        </div>
        <div class="row go">
          {#if status.stage !== 'served'}<a class="button main" href="#cook">{live || status.stage === 'cooking' ? 'Cook' : 'Start cooking'}</a>{/if}
          <a class="button" href="#meal">Open meal chart</a>
        </div>
      </div>

      {#if status.stage === 'cooking' || (live && status.stage === 'before')}
        <dl>
          {#if current.length}
            <div><dt>Now</dt><dd>{#each current as task (task.key)}<span><Icon name={task.step.kind} size={16} />{job(task)}, {task.due > status.minutes ? 'until' : 'due at'} {clock(at(serve, task.due))}</span>{/each}</dd></div>
          {/if}
          {#if next.length}
            <div><dt>{next[0].start > status.minutes ? `At ${clock(at(serve, next[0].start))}` : 'Next'}</dt><dd>{#each next as task (task.key)}<span><Icon name={task.step.kind} size={16} />{job(task)}</span>{/each}</dd></div>
          {/if}
        </dl>
      {/if}

      <MealStrip {plan} {serve} now={status.minutes} />
      <div class="foot">
        <span class="key"><i class="hands"></i>Hands-on, {duration(plan.handsOn)} in all</span>
        <span class="key"><i class="oven"></i>Oven</span>
        <span class="key"><i class="wait"></i>Hands-off</span>
        <span class="total">Total time: {duration(plan.total)}</span>
      </div>
    {/if}
  </section>

  <section class="card groceries">
    <h2>Groceries</h2>
    {#if !toBuy.length}
      <p class="quiet">Nothing on the list. Recipes in your meal fill it, and you can add your own items.</p>
    {:else if !left.length}
      <p>Everything is in the cart.</p>
    {:else}
      <p><strong>{left.length} to buy</strong>{#if left.length < toBuy.length}, {toBuy.length - left.length} in the cart{/if}</p>
      <progress max={toBuy.length} value={toBuy.length - left.length} aria-label="Groceries in the cart"></progress>
      <ul>
        {#each left.slice(0, LINES) as item (item.key ?? item.id)}
          <li>{#if item.key}{#if item.more || item.text}<b>{item.more || item.text}</b>{/if} {item.name}{:else}{item.text}{/if}</li>
        {/each}
      </ul>
      {#if left.length > LINES}<p class="quiet">and {left.length - LINES} more</p>{/if}
    {/if}
    <a class="button" href="#groceries">Open grocery list</a>
  </section>

  {#if app.savedMeals.length}
    <section class="recipes">
      <h2>Saved meals</h2>
      <SavedMeals />
    </section>
  {/if}

  {#if app.recipes.length}
    <section class="recipes">
      <div class="head">
        <h2>{app.recipes.length > TILES ? 'Newest recipes' : 'Your recipes'}</h2>
        <div class="row">
          {#if app.recipes.length > TILES}<a class="button" href="#recipes">All {app.recipes.length} recipes</a>{/if}
          <a class="button" href="#add"><Icon name="plus" />Add a recipe</a>
        </div>
      </div>
      <ul class="tiles">
        {#each newest as recipe (recipe.id)}
          {const own = $derived(buildPlan([{ recipe }]))}
          <li class="tile">
            <a href="#recipe-{recipe.id}">
              <div class="top">
                {#if recipe.image}
                  <img src={recipe.image} alt="" loading="lazy" />
                {:else}
                  <MealStrip plan={own} />
                {/if}
              </div>
              <h3>{recipe.title}</h3>
              <p class="quiet">{duration(own.total)}, {duration(own.handsOn)} hands-on</p>
            </a>
            {#if inMeal(recipe.id) && status.stage !== 'over'}
              <span class="in"><Icon name="check" />In this meal</span>
            {:else}
              <button class="button" aria-label="Add {recipe.title} to the meal" onclick={() => add(recipe)}>Add to meal</button>
            {/if}
          </li>
        {/each}
      </ul>
    </section>
  {/if}
</div>

<style>
  .home { display: grid; grid-template-columns: minmax(0, 1fr) 320px; gap: 24px; align-items: start; max-width: 1240px; margin: 0 auto; }
  .recipes { grid-column: 1 / -1; display: grid; gap: 12px; margin-top: 8px; }
  @media (max-width: 900px) { .home { grid-template-columns: minmax(0, 1fr); gap: 16px; } }

  .meal { display: grid; gap: 16px; padding: clamp(16px, 2.4vw, 28px); }
  .head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px 24px; }
  .meal .head > div:first-child { flex: 1 1 300px; }
  .when { margin-top: 6px; font-size: 1.05rem; }
  dl { display: grid; gap: 8px; margin: 0; padding: 12px 14px; border-radius: 8px; background: var(--paper); }
  dl > div { display: grid; grid-template-columns: 92px 1fr; gap: 12px; }
  dt { font-weight: 700; }
  dd { margin: 0; display: grid; gap: 4px; }
  dd span { display: flex; gap: 8px; }
  dd :global(svg) { margin-top: 4px; }
  .foot { display: flex; flex-wrap: wrap; gap: 4px 18px; font-size: 0.88rem; color: var(--quiet); }
  .key { display: inline-flex; align-items: center; gap: 6px; }
  .key i { width: 16px; height: 12px; border-radius: 4px; }
  .hands { background: var(--hands); }
  .oven { background: var(--oven); }
  .wait { background: var(--wait); }
  .total { margin-left: auto; color: var(--ink); font-weight: 700; }

  .groceries { display: grid; gap: 10px; padding: 20px; }
  .groceries ul { list-style: none; margin: 0; padding: 0; }
  .groceries li { padding: 7px 0; border-top: 1px solid var(--line); line-height: 1.35; }
  .groceries li:first-child { border-top: 0; }
  progress { appearance: none; width: 100%; height: 8px; border: 0; border-radius: 4px; overflow: hidden; background: var(--leaf); }
  progress::-webkit-progress-bar { background: var(--leaf); }
  progress::-webkit-progress-value { background: var(--leaf-edge); }
  progress::-moz-progress-bar { background: var(--leaf-edge); }

  .tiles { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 270px), 1fr)); gap: 16px; }
  .tile { display: flex; flex-direction: column; background: var(--card); border: 1px solid var(--line); border-radius: var(--radius); overflow: hidden; }
  .tile a { flex: 1; color: inherit; text-decoration: none; }
  .tile a:hover h3 { text-decoration: underline; }
  .tile a:focus-visible { outline-offset: -3px; }
  .top { height: 150px; display: grid; align-content: center; background: #fdf5e6; border-bottom: 1px solid var(--line); overflow: hidden; }
  .top > :global(.strip) { padding: 0 16px; }
  .top img { width: 100%; height: 150px; object-fit: cover; display: block; }
  .tile h3 { padding: 14px 16px 2px; }
  .tile p { padding: 0 16px; font-size: 0.9rem; }
  .tile > .button, .in { margin: 12px 16px 16px; align-self: start; }
  @media (max-width: 560px) {
    /* On a phone, a row with a small picture keeps the list short. */
    .tiles { gap: 10px; }
    .tile a { display: grid; grid-template-columns: 112px 1fr; grid-template-rows: auto 1fr; column-gap: 14px; }
    .top { grid-row: 1 / 3; height: 100%; min-height: 128px; border: 0; }
    .top { position: relative; }
    .top img { position: absolute; inset: 0; height: 100%; }
    .top > :global(.strip) { padding: 0 10px; }
    .tile { position: relative; }
    .tile h3 { padding: 14px 12px 2px 0; }
    .tile p { padding: 0 12px 62px 0; }
    .tile > .button, .in { position: absolute; left: 126px; bottom: 12px; margin: 0; }
  }
  .in { display: inline-flex; align-items: center; gap: 6px; min-height: 44px; color: var(--leaf-ink); font-weight: 700; }
</style>
