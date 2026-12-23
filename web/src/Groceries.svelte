<script>
  import { canPaste, groceriesPdf } from '#api';
  import { app, attempt, changeGroceries } from './lib/store.svelte.js';
  import { bySection, buildList, exportGroups, exportText, SECTIONS, sectionFor, suggestions } from './lib/groceries.js';
  import { mealDishes } from './lib/schedule.js';
  import Icon from './Icon.svelte';

  const dishes = $derived(mealDishes(app.meal, app.recipes));
  const all = $derived(buildList(dishes, app.groceries));
  const items = $derived(all.filter((i) => !i.gone));
  const deleted = $derived(all.filter((i) => i.gone));
  const groups = $derived(bySection(items, app.groceries.extras));
  const pairs = $derived(suggestions(items, app.groceries));
  const toBuy = $derived([...items.filter((i) => !i.staple), ...app.groceries.extras]);
  const got = $derived(toBuy.filter((i) => i.done).length);

  let open = $state(null);
  let extra = $state('');
  let note = $state('');
  let copyBox = $state('');
  let clearing = $state(false);

  function add(event) {
    event.preventDefault();
    const text = extra.trim();
    if (!text) return;
    // crypto.randomUUID needs HTTPS, which the home address doesn't have.
    const id = `x${Date.now().toString(36)}${Math.random().toString(36).slice(2, 8)}`;
    changeGroceries({ op: 'add', id, text, section: sectionFor(text) });
    extra = '';
  }
  let undo = $state.raw(null); // the last delete: { name, changes that put it back }
  let undoTimer;
  function remove(name, change, ...back) {
    changeGroceries(change);
    undo = { name, back };
    clearTimeout(undoTimer);
    undoTimer = setTimeout(() => (undo = null), 10000);
  }
  const removeItem = (item) =>
    remove(item.name, { op: 'hide', key: item.key, recipes: item.recipes }, { op: 'hide', key: item.key, recipes: null });
  const removeExtra = ({ id, text, section, done }) =>
    remove(text, { op: 'remove', id }, { op: 'add', id, text, section }, ...(done ? [{ op: 'done', id, on: true }] : []));
  function putBack() {
    undo.back.forEach(changeGroceries);
    undo = null;
  }
  $effect(() => () => clearTimeout(undoTimer));
  const tick = (item) => changeGroceries({ op: 'tick', key: item.key, bought: item.done ? null : { ...item.total } });

  async function copy() {
    const text = exportText(groups);
    copyBox = '';
    let copied = false;
    try {
      await navigator.clipboard.writeText(text);
      copied = true;
    } catch {
      // Plain http pages can't use the clipboard directly, so select some text and copy that.
      const box = Object.assign(document.createElement('textarea'), { value: text, readOnly: true });
      box.style.cssText = 'position:fixed;top:0;opacity:0;font-size:16px';
      document.body.append(box);
      box.select();
      box.setSelectionRange(0, text.length);
      copied = document.execCommand('copy');
      box.remove();
    }
    note = copied ? 'Copied. Paste it into any notes app.' : 'Your browser won’t copy it. Select the text below instead.';
    if (!copied) copyBox = text;
  }

  let making = $state(false);
  async function savePdf() {
    making = true;
    const title = dishes.length ? `For ${dishes.map((d) => `${d.recipe.title} (serves ${d.servings})`).join(', ')}` : '';
    const file = await attempt(() => groceriesPdf(title, exportGroups(groups)));
    making = false;
    if (!file) return;
    const link = Object.assign(document.createElement('a'), { href: URL.createObjectURL(file), download: 'groceries.pdf' });
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 60000);
  }
</script>

<div class="stack page">
  <div>
    <h1>Groceries</h1>
    {#if dishes.length}
      <p class="quiet">For {#each dishes as d, i (d.recipe.id)}{i ? ', ' : ''}{d.recipe.title} (serves {d.servings}){/each}. <a href="#meal">Change the meal</a></p>
    {:else}
      <p class="quiet">Recipes in your meal fill this list. <a href="#meal">Choose some</a>, or add your own items below.</p>
    {/if}
  </div>

  {#if app.offline}
    <p class="offline" role="status"><Icon name="warn" /> No connection. Your changes are kept here and sent when it’s back.</p>
  {/if}

  <form class="add" onsubmit={add}>
    <label>Add something else <input bind:value={extra} maxlength="200" autocomplete="off" enterkeyhint="done" /></label>
    <button class="button main" disabled={!extra.trim()}>Add</button>
  </form>

  {#each pairs as { from, to } (from.key + to.key)}
    <div class="ask">
      <span>Are <strong>{to.name}</strong> and <strong>{from.name}</strong> the same thing?</span>
      <div class="row">
        <button class="button" onclick={() => changeGroceries({ op: 'same', key: from.key, to: to.key })}>Yes, add them up</button>
        <button class="button" onclick={() => changeGroceries({ op: 'split', key: from.key, to: to.key })}>No</button>
      </div>
    </div>
  {/each}

  {#if toBuy.length}<p class="count" aria-live="polite"><strong>{got} of {toBuy.length}</strong> in the cart</p>{/if}

  {#each groups as group (group.name)}
    <section class={["card", { check: group.check }]}>
      <h2>{group.name}</h2>
      {#if group.check}<p class="quiet">Staples you probably have at home.</p>{/if}
      <ul>
        {#each group.items as item (item.key)}
          <li class={{ done: item.done }}>
            <label>
              <input type="checkbox" checked={item.done} onchange={() => tick(item)} />
              <span>
                <span class="what">{#if item.text}<b>{item.text}</b>{/if} {item.name}</span>
                {#if item.more}<span class="more">{item.more} more to buy</span>{/if}
                <span class="from">{#each item.sources as s, i (s.title + i)}{i ? ' · ' : ''}{s.title}{item.sources.length > 1 ? `: ${s.text}` : ''}{/each}</span>
              </span>
            </label>
            <button class="options" aria-label="Options for {item.name}" aria-expanded={open === item.key} onclick={() => (open = open === item.key ? null : item.key)}><Icon name="more" /></button>
            <button class="options" aria-label="Delete {item.name}" onclick={() => removeItem(item)}><Icon name="trash" /></button>
            {#if open === item.key}
              <div class="detail">
                {#if !item.staple}
                  <label>Store section
                    <select value={item.section} onchange={(e) => changeGroceries({ op: 'section', key: item.key, section: e.target.value })}>
                      {#each SECTIONS as s (s)}<option>{s}</option>{/each}
                    </select>
                  </label>
                {/if}
                <button class="button" onclick={() => { changeGroceries({ op: 'staple', key: item.key, on: !item.staple }); open = null; }}>{item.staple ? 'Not a staple, put it on the list' : 'We always have this'}</button>
                {#each item.merged as name (name)}
                  <button class="button" onclick={() => changeGroceries({ op: 'split', key: name, to: item.key })}>Separate {name}</button>
                {/each}
              </div>
            {/if}
          </li>
        {/each}
        {#each group.extras as item (item.id)}
          <li class={['extra', { done: item.done }]}>
            <label>
              <input type="checkbox" checked={item.done} onchange={() => changeGroceries({ op: 'done', id: item.id, on: !item.done })} />
              <span><span class="what">{item.text}</span><span class="from">Added by you</span></span>
            </label>
            <button class="options" aria-label="Delete {item.text}" onclick={() => removeExtra(item)}><Icon name="trash" /></button>
          </li>
        {/each}
      </ul>
    </section>
  {/each}

  {#if deleted.length}
    <details class="card check">
      <summary>Deleted ({deleted.length})</summary>
      <ul>
        {#each deleted as item (item.key)}
          <li class="back">
            <span>{item.name}</span>
            <button class="button" aria-label="Put {item.name} back" onclick={() => changeGroceries({ op: 'hide', key: item.key, recipes: null })}>Put back</button>
          </li>
        {/each}
      </ul>
    </details>
  {/if}

  {#if groups.length}
    <div class="row">
      <button class="button" onclick={copy}>Copy as text</button>
      {#if canPaste}<button class="button" disabled={making} onclick={savePdf}>{making ? 'Making the PDF…' : 'Save as PDF'}</button>{/if}
      {#if clearing}
        <span>Untick everything, bring back deleted ingredients and remove your bought extras?</span>
        <button class="button danger" onclick={() => { changeGroceries({ op: 'clear' }); clearing = false; }}>Clear</button>
        <button class="button" onclick={() => (clearing = false)}>Keep</button>
      {:else}
        <button class="button" onclick={() => (clearing = true)}>Start a new shop</button>
      {/if}
    </div>
    <p role="status">{note}</p>
    {#if copyBox}<textarea rows="10" readonly value={copyBox} aria-label="Grocery list as text" onfocus={(e) => e.target.select()}></textarea>{/if}
  {/if}

  <div class="undo" role="status">
    {#if undo}<span>Deleted {undo.name}</span><button class="button" onclick={putBack}>Undo</button>{/if}
  </div>
</div>

<style>
  .page { max-width: 720px; }
  .offline { display: flex; gap: 8px; align-items: center; padding: 10px 14px; border-radius: 8px; background: var(--warn-bg); color: var(--warn); font-weight: 700; position: sticky; top: 8px; z-index: 5; }
  .add { display: grid; grid-template-columns: 1fr auto; gap: 8px; align-items: end; }
  .ask { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; padding: 10px 14px; border-radius: 8px; background: #fdf3df; }
  .card { padding: 12px 6px 4px 14px; }
  .check { background: none; border-style: dashed; }
  ul { list-style: none; margin: 4px 0 0; padding: 0; }
  li { display: grid; grid-template-columns: 1fr 40px 40px; border-top: 1px solid var(--line); }
  li > label { display: grid; grid-template-columns: 26px 1fr; gap: 12px; align-items: center; min-height: 52px; padding: 7px 0; font-weight: 400; font-size: 1rem; cursor: pointer; }
  .extra > label { grid-column: span 2; }
  .back { grid-template-columns: 1fr auto; align-items: center; padding: 4px 8px 4px 0; }
  summary { min-height: 44px; padding: 8px 0; cursor: pointer; font-weight: 700; color: var(--quiet); }
  .undo { position: sticky; bottom: 12px; z-index: 5; }
  .undo:not(:empty) { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 8px 8px 8px 16px; border-radius: 10px; background: var(--ink); color: #fff; }
  .undo span { overflow-wrap: anywhere; }
  input[type='checkbox'] { width: 26px; height: 26px; min-height: 0; margin: 0; accent-color: var(--leaf-edge); cursor: pointer; }
  li span span { display: block; }
  .what { line-height: 1.35; }
  .from { font-size: 0.85rem; color: var(--quiet); line-height: 1.35; }
  .more { color: var(--warn); font-weight: 700; font-size: 0.9rem; }
  .done .what { text-decoration: line-through; color: var(--quiet); }
  .options { border: 0; background: none; cursor: pointer; min-height: 44px; color: var(--quiet); border-radius: 8px; }
  .options:hover { background: #f8eedb; }
  .detail { grid-column: 1 / -1; display: flex; flex-wrap: wrap; gap: 8px; align-items: end; padding: 4px 8px 12px 38px; }
  .detail label { flex: 0 1 200px; }
</style>
