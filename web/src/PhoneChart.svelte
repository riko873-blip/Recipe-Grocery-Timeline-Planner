<script>
  import { at, clock, clockOn, duration, fitWidth, sameDay, dayName, ticks } from './lib/schedule.js';
  import { amountText, tempText } from './lib/units.js';
  import Icon from './Icon.svelte';

  /** The same chart, fitted to a phone held upright: one row per step, all in one screen's width. */
  let { plan, serve = null, warnings = [], onpick = () => {} } = $props();

  const FEW = 3; // ingredients shown before "+4 more"
  const fit = $derived(fitWidth(plan));
  const marks = $derived(ticks(plan, fit.place));
  const left = (minutes) => `${fit.place(minutes) * 100}%`;
  const width = (task) => `${(fit.place(task.end) - fit.place(task.start)) * 100}%`;

  const when = (minutes) => (serve ? clock(at(serve, minutes)) : `−${Math.floor(-minutes / 60)}:${String(-minutes % 60).padStart(2, '0')}`);
  const short = (minutes) => (serve ? clock(at(serve, minutes), { suffix: false }) : when(minutes));
  const otherDay = (minutes) => serve && !sameDay(at(serve, minutes), serve);

  // Each dish, then its parts ("Pita", "Hummus") in the order they start.
  const dishes = $derived(
    plan.dishes.map((dish, d) => {
      const tasks = plan.tasks.filter((t) => t.dish === d);
      const parts = [...new Set(tasks.map((t) => t.step.part ?? ''))].map((name) => ({ name, tasks: tasks.filter((t) => (t.step.part ?? '') === name) }));
      return { ...dish, tasks, parts, start: Math.min(0, ...tasks.map((t) => t.start)) };
    }),
  );
  const factor = (dish) => (dish.servings ? dish.servings / dish.recipe.servings : 1);
  const needs = (task) => task.step.ingredients.map((id) => task.recipe.ingredients.find((i) => i.id === id)).filter(Boolean);
  const clashes = (task) => warnings.flatMap((w, n) => (w.tasks.some((t) => t.key === task.key) ? [n + 1] : []));
</script>

<div class="chart">
  <div class="axis" aria-hidden="true">
    {#each marks as time, i (time)}
      <span class={{ first: !i, last: time === 0 }} style:left="calc(25px + (100% - 50px) * {fit.place(time)})">{#if otherDay(time)}<b>{dayName(at(serve, time))}</b> {/if}{time === 0 && !serve ? 'Serve' : short(time)}</span>
    {/each}
  </div>
  {#each dishes as dish (dish.recipe.id)}
    <details open>
      <summary>
        <h3>{dish.recipe.title}</h3>
        <span class="quiet">{serve ? `from ${clockOn(at(serve, dish.start), serve)}` : duration(-dish.start)}</span>
      </summary>
      {#each dish.parts as part (part.name)}
        {#if part.name && dish.parts.length > 1}<h4>{part.name}</h4>{/if}
        <ul>
          {#each part.tasks as task (task.key)}
            {const step = $derived(task.step)}
            {const food = $derived(needs(task))}
            <li>
              <button class={step.kind} onclick={() => onpick(task)}>
                <span class="line">
                  <span class="time">{when(task.start)}</span>
                  <strong>{step.title}</strong>
                  {#each clashes(task) as n (n)}<b class="clash" title="Clash {n}">{n}</b>{/each}
                  <span class="how"><Icon name={step.kind} size={13} />{step.estimated ? '~' : ''}{duration(step.minutes)}</span>
                </span>
                {#if step.temp}<span class="quiet small">{tempText(step.temp)}</span>{/if}
                {#if food.length}
                  <span class="food">
                    {#each food.slice(0, FEW) as i (i.id)}<span>{#if amountText(i, factor(dish))}<b>{amountText(i, factor(dish))}</b>{/if} {i.name}</span>{/each}
                    {#if food.length > FEW}<span>+{food.length - FEW} more</span>{/if}
                  </span>
                {/if}
                <span class="track">
                  {#each fit.gaps as gap (gap.start)}<i class="gap" style:left={left(gap.start)} style:right="{(1 - fit.place(gap.end)) * 100}%"></i>{/each}
                  <i class="bar" style:left={left(task.start)} style:width={width(task)}></i>
                </span>
              </button>
            </li>
          {/each}
        </ul>
      {/each}
    </details>
  {/each}
  {#if fit.gaps.length}<p class="quiet small">Striped stretches are long waits, drawn shorter to fit.</p>{/if}
</div>

<style>
  .chart { display: grid; gap: 10px; }
  .axis {
    position: sticky; top: 0; z-index: 4; height: 30px; margin: 0 -12px; background: var(--paper); border-bottom: 1px solid var(--line);
    font-size: 0.82rem; font-weight: 700; font-variant-numeric: tabular-nums;
  }
  /* The labels line up with the bars, which sit this far inside the card. */
  .axis span { position: absolute; top: 5px; translate: -50%; white-space: nowrap; }
  .axis .first { translate: 0; }
  .axis .last { translate: -100%; }
  .axis b { color: var(--accent); }
  details { background: var(--card); border: 1px solid var(--line); border-radius: var(--radius); }
  summary { display: flex; align-items: center; justify-content: space-between; gap: 10px; min-height: 48px; padding: 6px 12px; cursor: pointer; list-style: none; }
  summary::-webkit-details-marker { display: none; }
  summary::after { content: ''; flex: none; width: 8px; height: 8px; margin: -4px 4px 0 0; border: solid var(--quiet); border-width: 0 2px 2px 0; rotate: 45deg; }
  details[open] summary::after { rotate: 225deg; margin-top: 4px; }
  summary h3 { flex: 1; }
  summary .quiet { font-size: 0.88rem; white-space: nowrap; }
  h4 { margin: 0; padding: 10px 12px 4px; font: 700 0.9rem/1.2 inherit; font-family: var(--title); color: var(--accent); }
  ul { list-style: none; margin: 0; padding: 0; }
  li { border-top: 1px solid var(--line); }
  button { display: grid; gap: 5px; width: 100%; padding: 9px 12px 10px; border: 0; background: none; text-align: left; cursor: pointer; }
  button:focus-visible { outline-offset: -3px; }
  .line { display: flex; align-items: baseline; gap: 8px; }
  .line strong { flex: 1; overflow-wrap: anywhere; line-height: 1.3; }
  .time { flex: 0 0 68px; font-size: 0.9rem; font-variant-numeric: tabular-nums; white-space: nowrap; }
  .how { display: inline-flex; align-items: center; gap: 4px; align-self: center; font-size: 0.88rem; font-weight: 700; white-space: nowrap; }
  .hands .how { color: var(--hands); }
  .oven .how { color: var(--oven); }
  .wait .how { color: #85560b; }
  .small { font-size: 0.85rem; }
  .food { display: flex; flex-wrap: wrap; gap: 4px; }
  .food > span { padding: 1px 7px; border-radius: 6px; background: var(--leaf); color: var(--leaf-ink); font-size: 0.85rem; }
  .track { position: relative; height: 12px; border-radius: 4px; background: #f6eddc; overflow: hidden; }
  .bar { position: absolute; inset: 0 auto; min-width: 5px; border-radius: 4px; }
  .hands .bar { background: var(--hands); }
  .oven .bar { background: var(--oven); }
  .wait .bar { background: #e9a83c; }
  .gap { position: absolute; inset: 0 auto; background: repeating-linear-gradient(135deg, transparent 0 4px, var(--dots) 4px 5px); }
  .clash { align-self: center; min-width: 20px; line-height: 20px; border-radius: 10px; background: var(--warn); color: #fff; font-size: 0.78rem; text-align: center; }
</style>
