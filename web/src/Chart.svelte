<script>
  import { layoutPlan, at, clock, dayName, duration, sameDay } from './lib/schedule.js';
  import { amountText, tempText } from './lib/units.js';
  import Icon from './Icon.svelte';

  /** `serve` is a Date, or null to count down to serving instead of showing clock times. */
  let { plan, serve = null, warnings = [], onpick = () => {} } = $props();

  const grid = $derived(layoutPlan(plan));
  const last = $derived(grid.times.length + 1); // grid line where Serve starts
  // Rows: 1 clock, then for each dish a name, its ingredients and a gap.
  const tops = $derived.by(() => {
    let row = 2;
    return grid.dishes.map((d) => {
      const top = row;
      row += d.rows.length + 2;
      return top;
    });
  });
  const bottom = $derived((tops.at(-1) ?? 2) + (grid.dishes.at(-1)?.rows.length ?? 0) + 1);
  const longDay = $derived(serve && !sameHalf(at(serve, plan.start), serve));

  function sameHalf(a, b) {
    return sameDay(a, b) && a.getHours() < 12 === b.getHours() < 12;
  }
  function label(minutes, index) {
    if (!serve) return { text: `−${Math.floor(-minutes / 60)}:${String(-minutes % 60).padStart(2, '0')}` };
    const time = at(serve, minutes);
    const before = index ? at(serve, grid.times[index - 1]) : serve;
    return { text: clock(time, { suffix: longDay }), day: sameDay(time, before) ? '' : dayName(time) };
  }
  const detail = (step) => `${step.estimated ? '~' : ''}${duration(step.minutes)}`;
</script>

<div class="scroll">
  <div class="chart" style:grid-template-columns="minmax(170px, 210px) repeat({grid.times.length - 1}, minmax(84px, 1fr)) 84px" style:min-width="{294 + 84 * (grid.times.length - 1)}px">
    {#each grid.times.slice(0, -1) as time, i (time)}
      {const mark = $derived(label(time, i))}
      <div class="time" style:grid-area="1 / {i + 2}"><b>{mark.day ?? ''}</b>{mark.text}</div>
    {/each}
    {#each grid.dishes as dish, d (dish.recipe.id)}
      <div class="panel" style:grid-area="{tops[d]} / 1 / {tops[d] + dish.rows.length + 1} / {last}"></div>
    {/each}
    {#each grid.times.slice(0, -1) as time, i (time)}
      <div class="tick" style:grid-area="1 / {i + 2} / {bottom} / {i + 3}"></div>
    {/each}

    {#each grid.dishes as dish, d (dish.recipe.id)}
      {const top = $derived(tops[d])}
      {const factor = $derived(dish.servings ? dish.servings / dish.recipe.servings : 1)}
      <h3 style:grid-area="{top} / 1">{dish.recipe.title}</h3>
      {#each dish.rows as row, r (r)}
        <div class="side" style:grid-area="{top + 1 + r} / 1">
          {#if row.ingredient}
            <div class={["ingredient", { loose: row.loose }]}>
              {#if amountText(row.ingredient, factor)}<b>{amountText(row.ingredient, factor)}</b>{/if}
              {row.ingredient.name}
              {#if row.loose}<em>not in a step yet</em>{/if}
            </div>
          {:else}
            <span class="quiet">{row.step.preheat ? '(oven)' : row.step.title === 'Prep' ? '(prep)' : ''}</span>
          {/if}
        </div>
        {#if row.ingredient && row.until > 0}
          <div class="lead" style:grid-area="{top + 1 + r} / 2 / auto / {row.until + 2}"></div>
        {/if}
      {/each}
      {#each dish.boxes as box (box.task.key)}
        {const step = $derived(box.task.step)}
        {#if box.needed > box.to}
          <div class="gap" style:grid-area="{top + 1 + box.top} / {box.to + 2} / span {box.span} / {box.needed + 2}"></div>
        {/if}
        <button
          class="step {step.kind}"
          style:grid-area="{top + 1 + box.top} / {box.from + 2} / span {box.span} / {box.to + 2}"
          onclick={() => onpick(box.task)}
          title={step.text}
        >
          <span class="what">{step.title}</span>
          {#if step.temp && !step.preheat}<span>{tempText(step.temp)}</span>{/if}
          <span class="how"><Icon name={step.kind} size={13} />{detail(step)}</span>
        </button>
      {/each}
      <div class="space" style:grid-area="{top + dish.rows.length + 1} / 1"></div>
    {/each}

    <div class="serve" style:grid-area="2 / {last} / {bottom} / {last + 1}">
      <span>Serve</span>
      {#if serve}<small>{clock(serve)}</small>{/if}
    </div>
    {#each warnings as clash, n (clash.id)}
      <div class="clash" style:grid-area="{bottom + 1} / {grid.times.indexOf(clash.start) + 2} / auto / {grid.times.indexOf(clash.end) + 2}">
        <span>{n + 1}</span>
      </div>
    {/each}
  </div>
</div>

<style>
  .scroll { overflow-x: auto; padding-bottom: 4px; }
  .chart { display: grid; grid-auto-rows: auto; font-size: 13px; line-height: 1.3; }
  .time { align-self: end; padding: 0 0 6px 5px; font-variant-numeric: tabular-nums; white-space: nowrap; }
  .time b { display: block; color: var(--accent); }
  .panel { background: var(--card); border: 1px solid var(--line); border-radius: var(--radius); }
  .tick { border-left: 1px dashed var(--dots); margin-top: 20px; }
  h3 { padding: 10px 12px 6px; position: sticky; left: 0; z-index: 3; grid-column-end: span 4 !important; justify-self: start; }
  .side {
    position: sticky; left: 0; z-index: 2; display: grid; align-items: center; min-height: 34px;
    padding: 2px 0 2px 10px; margin-left: 1px; background: var(--card);
  }
  .side > span { padding-left: 10px; }
  .ingredient {
    align-self: stretch; align-content: center; padding: 5px 8px 5px 10px; border-radius: 7px; background: var(--leaf); color: var(--leaf-ink);
    box-shadow: inset 4px 0 var(--leaf-edge); overflow-wrap: anywhere;
  }
  .ingredient.loose { background: none; outline: 1px dashed var(--leaf-edge); outline-offset: -1px; }
  .ingredient em { display: block; color: var(--warn); font-style: normal; }
  .lead { align-self: center; height: 0; border-top: 1.5px solid #8fb39d; position: relative; }
  .lead::after { content: ''; position: absolute; right: -2px; top: -4px; width: 7px; height: 7px; border-radius: 50%; background: var(--leaf-edge); }
  .gap { align-self: center; border-top: 2px dotted var(--quiet); }
  .step {
    margin: 2px; padding: 5px 2px; border: 0; border-radius: 7px; cursor: pointer; display: flex; flex-direction: column;
    align-items: center; justify-content: center; gap: 2px; text-align: center; overflow-wrap: break-word; hyphens: auto; position: relative; z-index: 1;
    transition: filter 160ms ease-out;
  }
  /* On long steps the words stay in view while the chart scrolls sideways. */
  .step > span { max-width: 100%; position: sticky; left: 220px; right: 10px; }
  .step:hover { filter: brightness(1.08); }
  .step:focus-visible { z-index: 3; }
  .what { font-weight: 700; }
  .how { display: inline-flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 0 4px; }
  .hands { background: var(--hands); color: #fff; }
  .oven { background: var(--oven); color: #fff; }
  .wait { background: var(--wait); color: var(--wait-ink); }
  .space { height: 10px; }
  .serve {
    margin-left: 8px; border-radius: var(--radius); background: var(--ink); color: #fff; display: grid; place-content: center; text-align: center;
    font-family: var(--title); font-size: 1.05rem;
  }
  .serve small { font-size: 0.85rem; }
  .clash { border-top: 4px solid var(--warn); border-radius: 2px; margin: 6px 2px 0; display: grid; justify-items: center; }
  .clash span { margin-top: 3px; min-width: 22px; height: 22px; border-radius: 11px; background: var(--warn); color: #fff; font-weight: 700; text-align: center; line-height: 22px; }
</style>
