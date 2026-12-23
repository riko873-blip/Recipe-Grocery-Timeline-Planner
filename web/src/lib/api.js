async function call(method, path, body) {
  let response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error('Can’t reach the app’s server. Check your connection and try again.');
  }
  if (!response.ok) {
    const detail = (await response.json().catch(() => null))?.detail;
    const text = Array.isArray(detail) ? detail.map((d) => d.msg.replace(/^Value error, /, '')).join('. ') : detail;
    throw new Error(text || `The server answered with an error (${response.status}).`);
  }
  return response.status === 204 ? null : response.json();
}

export const canPaste = true;
export const listRecipes = () => call('GET', '/recipes');
export const saveRecipe = (r) => (r.id ? call('PUT', `/recipes/${r.id}`, r) : call('POST', '/recipes', r));
export const deleteRecipe = (id) => call('DELETE', `/recipes/${id}`);
export const getMeal = () => call('GET', '/meal');
export const saveMeal = (meal) => call('PUT', '/meal', meal);
export const parseRecipe = (ingredients, instructions) => call('POST', '/parse', { ingredients, instructions });
export const importLink = (url) => call('POST', '/import', { url });
export const parseLine = (text) => call('POST', '/parse-line', { text });
