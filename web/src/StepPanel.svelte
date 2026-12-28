<script>
  import { app, saveMeal, saveRecipe } from './lib/store.svelte.js';
  import { at, clockOn } from './lib/schedule.js';
  import { amountText } from './lib/units.js';
  import HelpChoice from './HelpChoice.svelte';
  import Icon from './Icon.svelte';
  import StepHelp from './StepHelp.svelte';

  let { task, serve, onclose } = $props();
  let dialog;
  $effect(() => dialog.showModal());

  const step = $derived(task.step);
  const item = $derived(app.meal.items.find((i) => i.recipe_id === task.recipe.id));
  const needs = $derived(step.ingredients.map((id) => task.recipe.ingredients.find((i) => i.id === id)).filter(Boolean));

  function change(values) {
    const recipe = app.recipes.find((r) => r.id === task.recipe.id);
    Object.assign(recipe.steps.find((s) => s.id === step.id), values);
    saveRecipe(recipe);
  }
  function setMinutes(event) {
    const minutes = Math.round(Number(event.target.value));
    if (minutes >= 1 && minutes <= 10080) change({ minutes, estimated: false });
    else event.target.value = step.minutes;
  }
  function setTemp(event) {
    const temp = Math.round(Number(event.target.value));
    change({ temp: temp >= 100 && temp <= 600 ? temp : null });
  }
  function setEarly(event) {
    const early = Math.max(0, Math.min(2880, Math.round(Number(event.target.value)) || 0));
    if (early) item.early[step.id] = early;
    else delete item.early[step.id];
    saveMeal();
  }
</script>

<dialog bind:this={dialog} {onclose} onclick={(e) => e.target === dialog && dialog.close()} aria-labelledby="step-title">
  <div class="stack inner">
    <div class="head">
      <div>
        <p class="quiet">{task.recipe.title}{step.part ? `: ${step.part}` : ''}</p>
        <h2 id="step-title">{step.title}</h2>
        <p><strong>{clockOn(at(serve, task.start), serve)} to {clockOn(at(serve, task.end), serve)}</strong></p>
      </div>
      <button class="button icon-button" aria-label="Close" onclick={() => dialog.close()}><Icon name="close" /></button>
    </div>
    {#if needs.length}
      <ul>{#each needs as i (i.id)}<li>{amountText(i, item ? item.servings / task.recipe.servings : 1)} {i.name}{i.prep ? `, ${i.prep}` : ''}</li>{/each}</ul>
    {/if}
    <StepHelp {task} />
    <HelpChoice />
    <div class="fields">
      <label>Minutes <input type="number" inputmode="numeric" min="1" max="10080" value={step.minutes} onchange={setMinutes} /></label>
      {#if step.kind === 'oven'}
        <label>Oven °F <input type="number" inputmode="numeric" min="100" max="600" value={step.temp} onchange={setTemp} /></label>
      {/if}
      <label>Finish early by (min) <input type="number" inputmode="numeric" min="0" max="2880" value={item?.early[step.id] ?? 0} onchange={setEarly} /></label>
    </div>
    {#if step.estimated}
      <div class="row guess">
        <span>~ This time is an estimate. The recipe doesn’t give one.</span>
        <button class="button" onclick={() => change({ estimated: false })}>It’s right</button>
      </div>
    {/if}
    <p class="quiet">Minutes and oven temperature are saved with the recipe. Finishing early applies to this meal only.</p>
  </div>
</dialog>

<style>
  dialog { border: 0; border-radius: 14px; padding: 0; width: min(520px, calc(100vw - 24px)); color: inherit; background: var(--card); max-height: calc(100dvh - 24px); overflow-y: auto; }
  dialog::backdrop { background: rgb(43 35 32 / 0.5); }
  .inner { padding: 20px; }
  .head { display: flex; align-items: start; justify-content: space-between; gap: 12px; }
  .fields { display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 12px; align-items: end; }
  ul { margin: 0; padding: 10px 12px 10px 30px; background: var(--leaf); color: var(--leaf-ink); border-radius: 8px; }
  .guess { justify-content: space-between; background: #fdf3df; border-radius: 8px; padding: 8px 12px; }
  .guess span { flex: 1 1 200px; }
</style>
