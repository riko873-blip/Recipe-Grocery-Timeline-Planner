<script>
  import { app, changeCook } from './lib/store.svelte.js';
  import { at, clock, clockOn, duration, mealDishes } from './lib/schedule.js';
  import { cookState, delay, finish, reopen, reverse } from './lib/cook.js';
  import { amountText, tempText } from './lib/units.js';
  import HelpChoice from './HelpChoice.svelte';
  import Icon from './Icon.svelte';
  import SaveMeal from './SaveMeal.svelte';
  import StepHelp from './StepHelp.svelte';

  const SOON = 3; // steps shown in full under "Next"

  let now = $state(new Date());
  $effect(() => {
    const timer = setInterval(() => (now = new Date()), 5000);
    return () => clearInterval(timer);
  });

  // Browsers only let a page keep the screen on at a secure (https) address.
  let staysOn = $state('wakeLock' in navigator);
  $effect(() => {
    if (!staysOn) return;
    let lock;
    let left = false;
    async function hold() {
      if (document.hidden) return;
      try {
        lock = await navigator.wakeLock.request('screen');
        if (left) lock.release();
      } catch {
        staysOn = false;
      }
    }
    hold();
    document.addEventListener('visibilitychange', hold);
    return () => {
      left = true;
      document.removeEventListener('visibilitychange', hold);
      lock?.release();
    };
  });

  const dishes = $derived(mealDishes(app.meal, app.recipes));
  const live = $derived(cookState(app.meal, app.recipes, now));
  const serveIn = $derived(-live.minutes);
  const soon = $derived(live.next.slice(0, SOON));
  const later = $derived(live.next.slice(SOON));
  // Small slips sort themselves out, so only a real delay is worth a warning.
  const behind = $derived(live.behind >= 3 ? Math.ceil(live.behind / 5) * 5 : 0);

  let undo = $state(null); // { change, text }
  function make(change, text = null) {
    undo = text ? { change: reverse(app.meal, change), text } : null;
    changeCook(change);
  }
  const late = (by) => make(delay(live, by), `Serving moved to ${clock(at(live.serve, by))}.`);

  const time = (minutes) => clockOn(at(live.serve, minutes), now);
  const needs = (task) => task.step.ingredients.map((id) => task.recipe.ingredients.find((i) => i.id === id)).filter(Boolean);
  const amount = (task, i) => amountText(i, dishes[task.dish].servings / task.recipe.servings);
  const gotKey = (task, i) => `${task.key}.${i.id}`;
  const waitingFor = (task) => live.now.find((t) => t.dish === task.dish && t.step.feeds === task.step.id);
</script>

{#snippet step(task, on)}
  <li class={["card step", task.step.kind, { on }]}>
    <div class="top">
      <span class="how"><Icon name={task.step.kind} size={16} />{task.step.estimated ? '~' : ''}{duration(task.step.minutes)}{task.step.temp ? ` · ${tempText(task.step.temp)}` : ''}</span>
      <strong class="time">
        {#if !on}
          {#if task.start <= live.minutes && waitingFor(task)}After “{waitingFor(task).step.title}”{:else}{time(task.start)}{/if}
        {:else if task.due > live.minutes}
          {duration(task.due - live.minutes)} left, until {time(task.due)}
        {:else}
          Due at {time(task.due)}
        {/if}
      </strong>
    </div>
    <div>
      {#if dishes.length > 1}<p class="quiet">{task.recipe.title}{task.step.part ? `: ${task.step.part}` : ''}</p>{/if}
      <h3>{task.step.title}</h3>
    </div>
    {#if needs(task).length}
      <ul class="needs" aria-label="Ingredients">
        {#each needs(task) as i (i.id)}
          {const got = $derived(app.meal.cook.got.includes(gotKey(task, i)))}
          <li>
            <label class={{ got }}>
              <input type="checkbox" checked={got} onchange={() => changeCook({ got: { [gotKey(task, i)]: !got } })} />
              <span>{#if amount(task, i)}<b>{amount(task, i)}</b>{/if} {i.name}{i.prep ? `, ${i.prep}` : ''}</span>
            </label>
          </li>
        {/each}
      </ul>
    {/if}
    <div class="text"><StepHelp {task} /></div>
    <button class={["button done", { main: on }]} aria-label="Done: {task.step.title}, {task.recipe.title}" onclick={() => make(finish(live, task), `Ticked off “${task.step.title}”.`)}><Icon name="check" />Done</button>
  </li>
{/snippet}

<div class="stack cook">
  {#if !dishes.length}
    <h1>Nothing to cook yet</h1>
    <p>Choose the dishes first. <a href="#meal">Plan a meal</a></p>
  {:else}
    <div class="head">
      <div>
        <h1>{live.now.length + live.next.length ? `Serve at ${time(0)}` : 'Everything’s ready'}</h1>
        <p class="quiet">
          {live.done.length} of {live.plan.tasks.length} steps done{#if serveIn > 0 && live.now.length + live.next.length}, {duration(serveIn)} to go{/if}
        </p>
      </div>
      <HelpChoice />
    </div>
    <progress max={live.plan.tasks.length} value={live.done.length} aria-label="Steps done"></progress>

    {#if undo}
      <div class="notice" role="status">
        <span>{undo.text}</span>
        <button class="button" onclick={() => { changeCook(undo.change); undo = null; }}>Undo</button>
      </div>
    {/if}

    {#if live.now.length + live.next.length}
      <section class="late" aria-label="Running late">
        <strong>Running late?</strong>
        <div class="row">{#each [5, 10, 15] as by (by)}<button class="button" onclick={() => late(by)}>{by} min later</button>{/each}</div>
        <p class="quiet">Moves serving and the steps you haven’t started. Food already cooking keeps its time.</p>
      </section>

      {#if behind}
        <div class="notice warn">
          <Icon name="warn" />
          <span>You’re about {duration(live.behind)} behind. Tick off what’s done, or serve later.</span>
          <button class="button" onclick={() => late(behind)}>Serve at {time(behind)}</button>
        </div>
      {/if}

      <div class="columns">
        <section class="stack" aria-labelledby="now">
          <h2 id="now">Now</h2>
          {#if live.now.length}
            <ul class="steps">{#each live.now as task (task.key)}{@render step(task, true)}{/each}</ul>
          {:else}
            <p class="card">{live.done.length ? 'Nothing to do' : 'Nothing to start'} until {time(live.next[0].start)}.</p>
          {/if}
        </section>

        <div class="stack">
          {#if soon.length}
            <section class="stack" aria-labelledby="next">
              <h2 id="next">Next</h2>
              <ul class="steps">{#each soon as task (task.key)}{@render step(task, false)}{/each}</ul>
            </section>
          {/if}
          {#if later.length}
            <details class="card">
              <summary>Later ({later.length})</summary>
              <ol>
                {#each later as task (task.key)}<li><span class="when">{time(task.start)}</span><span>{task.step.title}{#if dishes.length > 1}<span class="quiet">, {task.recipe.title}</span>{/if}</span></li>{/each}
              </ol>
            </details>
          {/if}
        </div>
      </div>

    {:else}
      <div class="card stack">
        <p>Enjoy your meal.</p>
        <SaveMeal />
      </div>
    {/if}

    {#if live.done.length}
      <details class="card">
        <summary>Done ({live.done.length})</summary>
        <ol>
          {#each live.done as task (task.key)}
            <li>
              <span class="what">{task.step.title}{#if dishes.length > 1}<span class="quiet">, {task.recipe.title}</span>{/if}</span>
              <button class="button" aria-label="Not done: {task.step.title}, {task.recipe.title}" onclick={() => make(reopen(live, task))}>Not done</button>
            </li>
          {/each}
        </ol>
      </details>
    {/if}

    {#if !staysOn}<p class="quiet">Your phone may turn its screen off while you cook. You can set the screen to stay on longer in your phone’s display settings.</p>{/if}
  {/if}
</div>

<style>
  .cook { max-width: 1100px; margin: 0 auto; }
  .head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px 24px; }
  progress { appearance: none; width: 100%; height: 8px; border: 0; border-radius: 4px; overflow: hidden; background: var(--leaf); }
  progress::-webkit-progress-bar { background: var(--leaf); }
  progress::-webkit-progress-value { background: var(--leaf-edge); }
  progress::-moz-progress-bar { background: var(--leaf-edge); }
  .notice { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; padding: 8px 8px 8px 14px; border-radius: var(--radius); background: var(--leaf); }
  .notice span { flex: 1 1 200px; }
  .notice.warn { background: var(--warn-bg); }
  .notice.warn > :global(svg) { color: var(--warn); }

  .columns { display: grid; grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); gap: 24px; align-items: start; }
  @media (max-width: 800px) { .columns { grid-template-columns: minmax(0, 1fr); } }
  .steps { list-style: none; margin: 0; padding: 0; display: grid; gap: 12px; }
  .step { display: grid; gap: 10px; }
  .step h3 { font-size: 1.15rem; }
  .step.on h3 { font-size: 1.5rem; }
  .text { display: grid; gap: 10px; }
  .text:empty { display: none; }
  .step.on .text { font-size: 1.12rem; }
  .top { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 6px 12px; }
  .how { display: inline-flex; align-items: center; gap: 6px; padding: 3px 10px; border-radius: 7px; font-weight: 700; font-size: 0.95rem; }
  .hands .how { background: var(--hands); color: #fff; }
  .oven .how { background: var(--oven); color: #fff; }
  .wait .how { background: var(--wait); color: var(--wait-ink); }
  .time { font-variant-numeric: tabular-nums; }
  .on .time { font-size: 1.1rem; }
  .needs { list-style: none; margin: 0; padding: 4px 12px; background: var(--leaf); color: var(--leaf-ink); border-radius: 8px; }
  .needs label { display: flex; align-items: center; gap: 12px; min-height: 44px; font-size: 1.05rem; font-weight: 400; cursor: pointer; }
  .needs input { flex: none; width: 22px; min-height: 22px; height: 22px; margin: 0; accent-color: var(--leaf-edge); }
  .got span { text-decoration: line-through; }
  .done { justify-self: stretch; }
  .on .done { min-height: 52px; font-size: 1.1rem; }

  summary { min-height: 28px; font-weight: 700; cursor: pointer; }
  ol { list-style: none; margin: 8px 0 0; padding: 0; }
  ol li { display: flex; align-items: center; gap: 12px; padding: 8px 0; border-top: 1px solid var(--line); }
  .when { flex: 0 0 78px; font-weight: 700; font-variant-numeric: tabular-nums; }
  .what { flex: 1; }
  .late { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 14px; }
  .late .button { padding: 9px 12px; }
  .late p { font-size: 0.9rem; }
</style>
