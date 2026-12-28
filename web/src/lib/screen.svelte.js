// What this phone or computer is like. Each one keeps its own choices.

const query = matchMedia('(max-width: 640px)');
const KEY = 'meal-timeline-help';

function saved() {
  try {
    return localStorage.getItem(KEY) !== 'brief';
  } catch {
    return true;
  }
}

export const screen = $state({
  narrow: query.matches,
  fullHelp: saved(), // false shows experienced cooks only the essentials
});
query.addEventListener('change', () => (screen.narrow = query.matches));

export function setHelp(full) {
  screen.fullHelp = full;
  try {
    localStorage.setItem(KEY, full ? 'full' : 'brief');
  } catch {
    // Without storage the choice lasts as long as the page is open.
  }
}
