<script>
  import { hasLogin } from '#api';
  import { app, keepInStep, load, signOut } from './lib/store.svelte.js';
  import Home from './Home.svelte';
  import Meal from './Meal.svelte';
  import Cook from './Cook.svelte';
  import Recipes from './Recipes.svelte';
  import Groceries from './Groceries.svelte';
  import AddRecipe from './AddRecipe.svelte';
  import Editor from './Editor.svelte';
  import SignIn from './SignIn.svelte';
  import Icon from './Icon.svelte';

  let page = $state(location.hash.slice(1) || 'home');
  const TABS = [['home', 'Home'], ['meal', 'Meal chart'], ['groceries', 'Groceries'], ['recipes', 'Recipes']];
  const tab = $derived(page === 'add' || page.startsWith('recipe') ? 'recipes' : page === 'cook' ? 'meal' : ['meal', 'groceries'].includes(page) ? page : 'home');
  const editing = $derived(page.startsWith('recipe-') ? page.slice(7) : null);
  const recipe = $derived(editing === 'new' ? app.drafts.new : app.recipes.find((r) => String(r.id) === editing));

  load();
  $effect(keepInStep);

  function changed() {
    page = location.hash.slice(1) || 'home';
    scrollTo(0, 0);
  }
</script>

<svelte:window onhashchange={changed} />

<header>
  <span class="name">Meal timeline</span>
  {#if !app.signedOut}
    <nav aria-label="Main">
      {#each TABS as [id, name] (id)}<a href="#{id}" aria-current={tab === id ? 'page' : undefined}>{name}</a>{/each}
    </nav>
  {/if}
</header>

{#if app.error}
  <div class="error" role="alert">
    <Icon name="warn" />
    <span>{app.error}</span>
    {#if !app.ready && !app.signedOut}<button class="button" onclick={load}>Try again</button>{/if}
    <button class="button icon-button" aria-label="Dismiss" onclick={() => (app.error = '')}><Icon name="close" /></button>
  </div>
{/if}

<main>
  {#if app.signedOut}
    <SignIn />
  {:else if !app.ready}
    {#if !app.error}<p class="quiet">Loading your recipes…</p>{/if}
  {:else if page === 'recipes'}
    <Recipes />
  {:else if page === 'groceries'}
    <Groceries />
  {:else if page === 'add'}
    <AddRecipe />
  {:else if editing && recipe}
    {#key editing}<Editor source={recipe} />{/key}
  {:else if editing}
    <p>That recipe isn’t here any more. <a href="#recipes">Back to recipes</a></p>
  {:else if page === 'meal'}
    <Meal />
  {:else if page === 'cook'}
    <Cook />
  {:else}
    <Home />
  {/if}
</main>

{#if hasLogin && app.ready && !app.signedOut}
  <footer><button class="button" onclick={signOut}>Sign out</button></footer>
{/if}

<style>
  header {
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 4px 24px;
    padding: 8px clamp(16px, 3vw, 32px); background: var(--accent); color: #fff;
  }
  .name { font-family: var(--title); font-size: 1.2rem; }
  nav { display: flex; gap: 4px; }
  nav a {
    display: flex; align-items: center; min-height: 44px; padding: 0 14px; border-radius: 8px; color: #fff; text-decoration: none; font-weight: 700;
  }
  nav a:hover { background: #7c2a0f; }
  @media (max-width: 480px) { header { justify-content: center; } nav { gap: 2px; } nav a { padding: 0 9px; font-size: 0.95rem; } }
  @media (max-width: 370px) { nav a { padding: 0 6px; font-size: 0.86rem; white-space: nowrap; } }
  nav a[aria-current] { background: var(--paper); color: var(--accent); }
  nav a:focus-visible { outline-color: #fff; }
  footer { padding: 0 16px 32px; text-align: center; }
  main { padding: 24px clamp(16px, 3vw, 32px) 64px; max-width: 1500px; margin: 0 auto; }
  .error {
    position: sticky; top: 0; z-index: 20; display: flex; align-items: center; gap: 12px; padding: 8px clamp(16px, 3vw, 32px);
    background: var(--warn-bg); color: var(--warn); font-weight: 700;
  }
  .error span { flex: 1; }
</style>
