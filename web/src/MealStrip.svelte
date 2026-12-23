<script>
  import { at, clockOn } from './lib/schedule.js';
  import { lanes, marks } from './lib/home.js';

  /** The plan drawn to scale. With `serve`, it gets clock times and dish names. */
  let { plan, serve = null, now = null } = $props();

  const total = $derived(Math.max(plan.total, 1));
  const left = (minutes) => ((minutes - plan.start) / total) * 100;
  const dishes = $derived(plan.dishes.map((d, i) => ({ title: d.recipe.title, ...lanes(plan.tasks.filter((t) => t.dish === i)) })));
  const cooking = $derived(now !== null && now > plan.start && now < 0);
</script>

<div class={['strip', { bare: !serve }]} aria-hidden="true">
  {#if serve}
    <div class="times">
      <span class="first">{clockOn(at(serve, plan.start), serve)}</span>
      {#each marks(plan, serve) as time (time)}
        <span class="mid" style:left="{left(time)}%">{clockOn(at(serve, time), serve)}</span>
      {/each}
      <span class="last">{clockOn(serve, serve)}</span>
    </div>
  {/if}
  <div class="dishes">
    {#if serve}
      {#each marks(plan, serve) as time (time)}<i class="mark" style:left="{left(time)}%"></i>{/each}
    {/if}
    {#each dishes as dish, d (d)}
      <div class="dish">
        {#if serve}<span class="name">{dish.title}</span>{/if}
        <div class="lanes" style:--count={dish.count}>
          {#each dish.placed as { task, lane } (task.key)}
            <div class="step {task.step.kind}" style:left="{left(task.start)}%" style:width="{(task.step.minutes / total) * 100}%" style:--lane={lane}>
              {#if serve}<span>{task.step.title}</span>{/if}
            </div>
          {/each}
        </div>
      </div>
    {/each}
    {#if cooking}<i class="now" style:left="{left(now)}%"></i>{/if}
  </div>
</div>

<style>
  .strip { --high: 28px; --gap: 3px; }
  .bare { --high: 14px; }
  .times { position: relative; height: 24px; font-size: 0.85rem; font-variant-numeric: tabular-nums; color: var(--quiet); }
  .times span { position: absolute; white-space: nowrap; }
  .first { left: 0; color: var(--ink); font-weight: 700; }
  .mid { transform: translateX(-50%); }
  .last { right: 0; color: var(--ink); font-weight: 700; }
  @media (max-width: 640px) { .mid { display: none; } .mark { display: none; } }
  .dishes { position: relative; display: grid; gap: 10px; }
  .mark, .now { position: absolute; top: 0; bottom: 0; width: 0; }
  .mark { border-left: 1px dashed var(--dots); }
  .now { border-left: 3px solid var(--ink); border-radius: 2px; margin-left: -1px; top: -4px; bottom: -4px; }
  .dish { position: relative; }
  .name { display: block; width: fit-content; max-width: 100%; margin-bottom: 3px; padding-right: 8px; background: var(--card); font-weight: 700; font-size: 0.92rem; }
  .lanes { position: relative; height: calc(var(--count) * (var(--high) + var(--gap)) - var(--gap)); }
  .step {
    position: absolute; top: calc(var(--lane) * (var(--high) + var(--gap))); height: var(--high); min-width: 3px;
    border-right: 2px solid transparent; border-radius: 6px; background-clip: padding-box; overflow: hidden; container-type: inline-size;
  }
  .bare .step { border-radius: 4px; }
  .step span { display: block; padding: 0 8px; line-height: var(--high); font-size: 0.8rem; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  @container (max-width: 64px) { .step span { display: none; } }
  .hands { background-color: var(--hands); color: #fff; }
  .oven { background-color: var(--oven); color: #fff; }
  .wait { background-color: var(--wait); color: var(--wait-ink); }
</style>
