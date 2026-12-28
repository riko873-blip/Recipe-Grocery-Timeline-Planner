<script>
  import { actions, explain, readyWhen, tools } from './lib/guide.js';
  import { screen } from './lib/screen.svelte.js';
  import Icon from './Icon.svelte';

  /** What to do in a step: everything, or just the essentials for cooks who chose brief help. */
  let { task } = $props();

  const step = $derived(task.step);
  const ready = $derived(readyWhen(step.text));
  // A sentence that only says when it's ready needn't be there twice.
  const todo = $derived(actions(step.text).filter((line) => line.replace(/[.!]$/, '') !== ready));
  const kit = $derived(tools(step.text));
  const terms = $derived(explain(task.recipe, step));
</script>

{#snippet instructions()}
  {#if todo.length > 1}
    <ol class="todo">{#each todo as line, n (n)}<li>{line}</li>{/each}</ol>
  {:else}
    <p class="todo">{todo[0] ?? ''}</p>
  {/if}
{/snippet}

{#if step.text && step.text !== step.title}
  {#if screen.fullHelp}
    {#if kit.length}<p class="kit"><b>Get out:</b> {kit.join(', ')}</p>{/if}
    {@render instructions()}
  {/if}
  {#if ready}<p class="ready"><Icon name="check" /><span><b>Ready when:</b> {ready}</span></p>{/if}
  {#if screen.fullHelp && terms.length}
    <dl>
      {#each terms as { term, text } (term)}<div><dt>{term}</dt><dd>{text}</dd></div>{/each}
    </dl>
  {:else if !screen.fullHelp}
    <details>
      <summary>Full instructions</summary>
      {@render instructions()}
    </details>
  {/if}
{/if}

<style>
  .todo { margin: 0; line-height: 1.5; }
  ol.todo { padding: 0; list-style: none; counter-reset: n; display: grid; gap: 8px; }
  ol.todo li { counter-increment: n; display: grid; grid-template-columns: 26px 1fr; }
  ol.todo li::before { content: counter(n) '.'; font-weight: 700; color: var(--accent); }
  .kit { font-size: 0.95rem; }
  .ready { display: flex; gap: 8px; color: var(--leaf-ink); font-size: 1rem; }
  .ready :global(svg) { margin-top: 3px; color: var(--leaf-edge); }
  dl { margin: 0; padding: 10px 14px; display: grid; gap: 8px; border-radius: 8px; background: #fbf1dd; font-size: 0.95rem; line-height: 1.45; }
  dt { font-weight: 700; }
  dd { margin: 0; }
  summary { min-height: 44px; display: flex; align-items: center; color: var(--accent); text-decoration: underline; cursor: pointer; font-size: 0.95rem; }
</style>
