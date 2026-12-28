<script>
  import { screen, setHelp } from './lib/screen.svelte.js';
</script>

<div class="row" role="group" aria-label="Step help">
  <span>Step help</span>
  <button class="button" aria-pressed={screen.fullHelp} onclick={() => setHelp(true)}>Full</button>
  <button class="button" aria-pressed={!screen.fullHelp} onclick={() => setHelp(false)}>Brief</button>
</div>

<style>
  span { font-size: 0.9rem; font-weight: 700; }
  [aria-pressed='true'] { background: var(--ink); color: #fff; border-color: var(--ink); }
</style>
