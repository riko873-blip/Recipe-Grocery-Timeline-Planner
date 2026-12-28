<script>
  import { at, clock, dayName, duration, sameDay } from './lib/schedule.js';
  import { amountText, tempText } from './lib/units.js';
  import Icon from './Icon.svelte';

  let { plan, serve, onpick } = $props();
  const items = (task) =>
    task.step.ingredients
      .map((id) => task.recipe.ingredients.find((i) => i.id === id))
      .filter(Boolean)
      .map((i) => `${amountText(i, plan.dishes[task.dish].servings / task.recipe.servings)} ${i.name}`.trim());
</script>

<ol>
  {#each plan.tasks as task, i (task.key)}
    {const time = $derived(at(serve, task.start))}
    {#if !i || !sameDay(time, at(serve, plan.tasks[i - 1].start))}
      {#if !sameDay(time, serve) || i}<li class="day">{time.toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric' })}</li>{/if}
    {/if}
    <li>
      <button onclick={() => onpick(task)}>
        <span class="time">{clock(time)}</span>
        <span class="body {task.step.kind}">
          <span class="quiet">{task.recipe.title}{task.step.part ? `: ${task.step.part}` : ''}</span>
          <strong>{task.step.title}</strong>
          <span class="how">
            <Icon name={task.step.kind} size={15} />
            {task.step.estimated ? '~' : ''}{duration(task.step.minutes)}{task.step.temp ? ` · ${tempText(task.step.temp)}` : ''}
          </span>
          {#if items(task).length}
            <span class="needs">{#each items(task) as item (item)}<span>{item}</span>{/each}</span>
          {/if}
        </span>
      </button>
    </li>
  {/each}
  <li class="serve"><span class="time">{clock(serve)}</span><strong>Serve</strong></li>
</ol>

<style>
  ol { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
  button { display: grid; grid-template-columns: 78px 1fr; width: 100%; padding: 0; border: 0; background: none; text-align: left; cursor: pointer; border-radius: var(--radius); }
  .time { font-weight: 700; padding-top: 11px; font-variant-numeric: tabular-nums; }
  .body { display: grid; gap: 2px; padding: 10px 12px; background: var(--card); border: 1px solid var(--line); border-radius: var(--radius); }
  .body .quiet { font-size: 0.85rem; }
  .how { display: inline-flex; align-items: center; gap: 6px; justify-self: start; padding: 2px 9px; border-radius: 7px; font-size: 0.9rem; font-weight: 700; }
  .hands .how { background: var(--hands); color: #fff; }
  .oven .how { background: var(--oven); color: #fff; }
  .wait .how { background: var(--wait); color: var(--wait-ink); }
  .needs { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 4px; }
  .needs span { background: var(--leaf); color: var(--leaf-ink); border-radius: 7px; padding: 2px 8px; font-size: 0.9rem; }
  .day { font-family: var(--title); padding-top: 8px; }
  .serve { display: grid; grid-template-columns: 78px 1fr; }
  .serve strong { background: var(--ink); color: #fff; border-radius: var(--radius); padding: 11px 14px; }
</style>
