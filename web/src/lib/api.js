async function call(method, path, body) {
  let response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
      // A phone that has just lost its signal can otherwise wait for minutes.
      signal: AbortSignal.timeout(path.startsWith('/state') || path === '/groceries' ? 10000 : 60000),
    });
  } catch {
    throw Object.assign(new Error('Can’t reach the app’s server. Check your connection and try again.'), { offline: true });
  }
  if (!response.ok) {
    const detail = (await response.json().catch(() => null))?.detail;
    const text = Array.isArray(detail) ? detail.map((d) => d.msg.replace(/^Value error, /, '')).join('. ') : detail;
    throw Object.assign(new Error(text || `The server answered with an error (${response.status}).`), { status: response.status });
  }
  if (response.headers.get('content-type') === 'application/pdf') return response.blob();
  return response.status === 204 ? null : response.json();
}

export const canPaste = true;
export const hasLogin = true;
export const signIn = (password) => call('POST', '/login', { password });
export const signOut = () => call('POST', '/logout');
/** Everything, or only { version } if nothing changed since that version. */
export const getState = (since) => call('GET', since == null ? '/state' : `/state?since=${since}`);
export const saveRecipe = (r) => (r.id ? call('PUT', `/recipes/${r.id}`, r) : call('POST', '/recipes', r));
/** The recipe's steps read again by the current rules, not saved yet. */
export const rereadRecipe = (id) => call('POST', `/recipes/${id}/reread`);
export const deleteRecipe = (id) => call('DELETE', `/recipes/${id}`);
export const saveMeal = (meal) => call('PUT', '/meal', meal);
export const changeCook = (change) => call('POST', '/meal/cook', change);
export const keepMeal = ({ id, ...meal }) => (id ? call('PUT', `/saved-meals/${id}`, meal) : call('POST', '/saved-meals', meal));
export const deleteSavedMeal = (id) => call('DELETE', `/saved-meals/${id}`);
export const changeGroceries = (changes) => call('POST', '/groceries', { changes });
export const groceriesPdf = (title, groups) => call('POST', '/groceries/pdf', { title, groups });
export const parseRecipe = (ingredients, instructions) => call('POST', '/parse', { ingredients, instructions });
export const importLink = (url) => call('POST', '/import', { url });
export const getPicture = (url) => call('POST', '/picture', { url });
export const parseLine = (text) => call('POST', '/parse-line', { text });
