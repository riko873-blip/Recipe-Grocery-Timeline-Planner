<script>
  import { signIn } from './lib/store.svelte.js';

  let password = $state('');
  let problem = $state('');
  let busy = $state(false);

  async function submit(event) {
    event.preventDefault();
    busy = true;
    problem = '';
    try {
      await signIn(password);
    } catch (error) {
      problem = error.message;
    }
    busy = false;
  }
</script>

<form class="card stack" onsubmit={submit}>
  <h1>Sign in</h1>
  <!-- Password managers save a password more reliably with a name beside it. -->
  <input class="hidden" type="text" name="username" autocomplete="username" value="household" readonly tabindex="-1" aria-hidden="true" />
  <label>
    Household password
    <input
      type="password" name="password" autocomplete="current-password" required maxlength="200" bind:value={password}
      aria-invalid={!!problem} aria-describedby="problem"
    />
  </label>
  <p id="problem" class="problem" role="alert">{problem}</p>
  <button class="button main" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
  <p class="quiet">This phone or computer stays signed in for a year.</p>
</form>

<style>
  form { max-width: 380px; margin: 8vh auto 0; }
  .hidden { position: absolute; width: 1px; height: 1px; min-height: 0; padding: 0; border: 0; opacity: 0; pointer-events: none; }
  .problem { color: var(--warn); font-weight: 700; }
  .problem:empty { display: none; }
</style>
