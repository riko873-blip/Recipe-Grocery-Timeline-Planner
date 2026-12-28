// Extra help for a step, worked out from its own words: its actions one by one, how to tell
// it's ready, what to get out, and what the cooking terms in it mean.

// Each term is looked for in the step. The first that fit are shown, so the least familiar come first.
const TERMS = [
  [/\bshingl/i, 'Shingle', 'Lay slices in overlapping rows, like roof tiles, so the layer is even and has no gaps.'],
  [/\btug test|windowpane\b/i, 'Dough test', 'Gently stretch a small piece. If it thins out without tearing, it has been kneaded enough.'],
  [/\bstrength[- ]building fold|stretch and fold|\bfolds?\b(?=[^.]*\bdough)/i, 'Fold the dough', 'With wet hands, pull one edge up and over the middle. Turn the bowl and repeat on all four sides.'],
  [/\bcouche\b/i, 'Couche', 'A floured cloth that holds the shape of loaves while they rise. A floured kitchen towel, pleated between loaves, works too.'],
  [/\bcold[- ]ferment/i, 'Cold ferment', 'A slow rise in the fridge. It builds flavor, and the dough can wait until you’re ready.'],
  [/\b(?:pre-?shape|shap(?:e|ing) (?:into|each|it))\b/i, 'Shape dough', 'Tuck the edges underneath and roll it on the counter with a cupped hand until the top is smooth and tight.'],
  [/\bknead/i, 'Knead', 'Push the dough away with the heel of your hand, fold it back, turn and repeat until smooth and springy.'],
  [/\b(?:let (?:it )?rise|proof|proving)\b/i, 'Rise', 'Cover it and leave it somewhere warm. Go by size more than the clock: a cool kitchen takes longer.'],
  [/\bpizza (?:steel|stone)|steel\/stone\b/i, 'Pizza steel or stone', 'It needs about 45 minutes in the hot oven to heat through. A heavy baking sheet turned upside down also works.'],
  [/\bmandolin/i, 'Mandoline', 'A flat slicer that makes thin, even slices. Always use its hand guard. A sharp knife works, but takes longer.'],
  [/\bramekin/i, 'Ramekin', 'A small, straight-sided dish that can go in the oven.'],
  [/\bpoach/i, 'Poach', 'Cook gently in hot liquid with only a few small bubbles, below a full boil.'],
  [/\bdeglaz|scrape up\b/i, 'Browned bits', 'Pour liquid into the hot pan and scrape the bottom with a wooden spoon. What’s stuck there is flavor.'],
  [/\bblanch/i, 'Blanch', 'Boil for a minute or two, then move straight into ice water to stop the cooking and keep the color.'],
  [/\bbrais/i, 'Braise', 'Cook slowly in a covered pot with some liquid until tough meat turns tender.'],
  [/\bbast(?:e|ing)\b/i, 'Baste', 'Tilt the pan and spoon the hot fat over the food again and again.'],
  [/\bsear/i, 'Sear', 'Brown it in a very hot pan without moving it. If it sticks, give it another minute: it lets go once browned.'],
  [/\bsaut[eé]/i, 'Sauté', 'Cook in a little fat over medium to medium-high heat, stirring often.'],
  [/\bcaramelize/i, 'Caramelize', 'Cook slowly, stirring now and then, until soft, deep brown and sweet. Rushing it burns the edges.'],
  [/\btranslucent\b/i, 'Translucent', 'The onion has softened and looks glassy rather than white, but hasn’t browned.'],
  [/\bwilt/i, 'Wilt', 'The leaves go limp and shrink a lot. It takes only a minute or two.'],
  [/\bemulsif|\bstream in\b|slow(?:ly)? drizzle\b/i, 'Stream in', 'Pour in a thin, steady thread while mixing, so the oil blends in rather than separating.'],
  [/\bfold in|\bgently fold\b/i, 'Fold in', 'Cut down the middle with a spatula and sweep up from the bottom, turning the bowl. Stop as soon as it’s mixed.'],
  [/\bcream the\b/i, 'Cream', 'Beat butter and sugar until pale and fluffy. The butter should be soft enough to dent with a finger.'],
  [/\bpuls(?:e|ing)\b/i, 'Pulse', 'Run the machine in short bursts, so the pieces stay chunky.'],
  [/\bjulienne/i, 'Julienne', 'Cut into thin matchsticks.'],
  [/\bchiffonade/i, 'Chiffonade', 'Stack the leaves, roll them up and slice across into thin ribbons.'],
  [/\bmince/i, 'Mince', 'Chop as finely as you can, rocking the knife back and forth over the pile.'],
  [/\bdice[ds]?\b/i, 'Dice', 'Cut into small, even cubes, so they cook at the same speed.'],
  [/\bagainst the grain\b/i, 'Against the grain', 'Find the lines running through the meat and cut across them. It’s much more tender.'],
  [/\bdredg/i, 'Dredge', 'Coat lightly in flour or crumbs, then shake off the extra.'],
  [/\bzest\b/i, 'Zest', 'Grate only the colored outer skin. The white layer under it is bitter.'],
  [/\bpat(?:ted)?\b[^.]*\bdry\b/i, 'Pat dry', 'Press with paper towels. Wet food steams instead of browning.'],
  [/\b(?:cake tester|toothpick|skewer) (?:should|comes)|using a cake tester/i, 'Cake tester', 'A thin metal pin for checking doneness. A toothpick or the tip of a thin knife does the same.'],
  [/\bpressure (?:to )?(?:cooker|release)|high pressure\b/i, 'Pressure cooker', 'The time counts from when it reaches full pressure, which can take 10 to 20 minutes more. Never force the lid.'],
  [/\bparchment\b/i, 'Parchment', 'Non-stick baking paper. Wax paper is not the same and will smoke in the oven.'],
  [/\bto taste\b|\btaste (?:for|and)\b/i, 'Season to taste', 'Taste it, add a small pinch, and taste again. Too flat? Add salt. Too heavy? Add a squeeze of lemon.'],
  [/\brest(?:ing)?\b[^.]*\b(?:slic|carv|cutt)ing\b/i, 'Rest', 'Leave it alone so the juices settle. Cut too soon, they run out on the board.'],
  [/\bsimmer/i, 'Simmer', 'Small bubbles break the surface now and then. If it’s bubbling hard, turn the heat down.'],
  [/\bsalt (?:it )?(?:liberally|generously)\b|\b(?:generously|well|heavily)?[- ]?salted water\b/i, 'Salt the water', 'Use about a tablespoon of kosher salt for a big pot. It should taste like the sea.'],
]; // prettier-ignore

const HEATS = [
  [/\bmedium[- ]high\b(?=[^.]{0,20}\bheat)|\bheat\b[^.]{0,20}\bmedium[- ]high\b/i, 'Medium-high heat', 'Dial at about 7 of 10. Food sizzles steadily as soon as it goes in.'],
  [/\bmedium[- ]low\b(?=[^.]{0,20}\bheat)|\bheat\b[^.]{0,20}\bmedium[- ]low\b/i, 'Medium-low heat', 'Dial at about 3 of 10. You hear only a faint sizzle.'],
  [/\bmedium heat\b|\bheat to medium\b(?![- ](?:low|high))/i, 'Medium heat', 'Dial at about 5 of 10. Oil shimmers after a minute or two, and food sizzles gently.'],
  [/(?<!medium[- ])\bhigh heat\b/i, 'High heat', 'Dial at 8 to 10. A drop of water vanishes at once. Have everything ready before you start.'],
  [/(?<!medium[- ])\blow heat\b|\bheat to low\b/i, 'Low heat', 'Dial at about 2 of 10. Hardly any sizzle.'],
]; // prettier-ignore

// Safe temperatures inside the food, from the USDA. Checked in order.
const SAFE = [
  [/\b(?:chicken|turkey|duck|poultry)\b/i, 165, 'poultry'],
  [/\bground (?:beef|pork|lamb|veal|meat)\b|\bsausages?\b|\bmeatballs?\b/i, 160, 'ground meat'],
  [/\bpork\b/i, 145, 'pork', 'then rest it 3 minutes'],
  [/\b(?:beef|steaks?|lamb|veal|roast|brisket)\b/i, 145, 'whole cuts of beef and lamb', 'then rest it 3 minutes. Many people serve steak less done than that'],
  [/\b(?:fish|salmon|cod|tuna|halibut|trout|tilapia|shrimp)\b/i, 145, 'fish'],
]; // prettier-ignore
const NOT_MEAT = /\b(?:broth|stock|bouillon|sauce|gravy|seasoning|powder|fat)\b/i;
const COOKS_MEAT = /\b(?:bake|roast|grill|fry|sear|cook|simmer|boil|broil|poach|brown|braise)\b/i;

const TOOLS = [
  [/\bstand mixer\b/i, 'stand mixer'], [/\bdough hook\b/i, 'dough hook'], [/\bfood processor\b/i, 'food processor'], [/\bblender\b/i, 'blender'],
  [/\bpressure cooker|instant pot\b/i, 'pressure cooker'], [/\bslow cooker\b/i, 'slow cooker'], [/\bdutch oven\b/i, 'Dutch oven'],
  [/\bmandolin/i, 'mandoline'], [/\bbox grater\b/i, 'box grater'], [/\brolling pin\b/i, 'rolling pin'], [/\bpizza peel\b/i, 'pizza peel'],
  [/\bpizza (?:steel|stone)/i, 'pizza steel or stone'], [/\bcast[- ]iron (?:skillet|pan)\b/i, 'cast iron skillet'], [/\bskillet|frying pan\b/i, 'skillet'],
  [/\bsaucepan\b/i, 'saucepan'], [/\blarge (?:stock)?pot\b/i, 'large pot'], [/\bbaking dish\b/i, 'baking dish'], [/\bbaking pan\b/i, 'baking pan'],
  [/\b(?:baking sheets?|sheet (?:tray|pan)s?)\b/i, 'baking sheet'], [/\bramekins?\b/i, 'ramekins'], [/\bparchment\b/i, 'parchment paper'], [/\bfoil\b/i, 'foil'],
  [/\bpaper towels?\b/i, 'paper towels'], [/\bcutting board\b/i, 'cutting board'], [/\bwire rack\b/i, 'wire rack'], [/\bcake tester\b/i, 'cake tester or toothpick'],
  [/\brubber spatula\b/i, 'rubber spatula'], [/\bwhisk(?:ing)?\b/i, 'whisk'], [/\bcolander|\bdrain\b/i, 'colander'], [/\bthermometer\b/i, 'thermometer'],
  [/\b(?:slice|chop|dice|mince|cut) (?!to size)/i, 'sharp knife'], [/\bpeel /i, 'peeler'], [/\bgrate /i, 'grater'],
]; // prettier-ignore

const capital = (text) => text.charAt(0).toUpperCase() + text.slice(1);

/** The step's sentences, each one thing to do. */
export function actions(text) {
  return text
    .replace(/\s+/g, ' ')
    .split(/(?<=[.!?][”"’)]?)\s+(?=[A-Z(]|a [a-z]+ [a-z]+ should)/)
    .map((part) => part.trim())
    .reduce((all, part) => {
      // "(See the note.)" belongs to the sentence before it.
      if (part.startsWith('(') && all.length) all[all.length - 1] += ` ${part}`;
      else if (part) all.push(capital(part));
      return all;
    }, []);
}

const ABOUT_THE_PAN = /^(?:very |just |it’s )?(?:hot|smoking|shimmering|boiling|melted)$/i;

/** How the recipe says to tell the step is ready, or "". */
export function readyWhen(text) {
  const cues = [];
  for (const [, cue] of text.matchAll(/\buntil (?!all\b|used\b|you\b|ready\b|needed\b|serving\b)((?:[^.;(,]|,(?=[^.;(,]{2,25},? (?:and|or) )|,? (?:and|or) )+)/gi)) {
    cues.push(cue.replace(/,?\s+(?:about |for |around )*\d[\d\s–-]*(?:to \d+ )?(?:min|hour|sec).*$/i, '').replace(/,? and (?:then|stir|add|cook|transfer|remove|flip|serve)\b.*$/i, '').replace(/,? (?:and|or)$/i, '').trim());
  }
  const should = text.match(/\b(?:[a-z]+ ){0,3}should (?:be|have|feel|look|read|register|poke|spring) [^.;,(]+/i);
  if (should) cues.push(should[0].trim());
  const looks = text.match(/\bwhen the [a-z ]+? looks? [^.;,(]+/i);
  if (looks) cues.push(looks[0].replace(/^when /i, '').trim());
  return capital([...new Set(cues.filter((c) => c.length > 2 && c.length < 140 && !ABOUT_THE_PAN.test(c)))].slice(0, 2).join('; '));
}

export const tools = (text) => {
  const found = TOOLS.filter(([words]) => words.test(text)).map(([, name]) => name);
  const better = { skillet: 'cast iron skillet', 'sharp knife': 'mandoline' };
  return found.filter((name) => !found.includes(better[name]));
};

/** The meat in a step, if this is the last time it's cooked: the moment to check it. */
function meatToCheck(recipe, step) {
  if (step.preheat || !COOKS_MEAT.test(step.text) || /\binternal\b|\b1[4-7]\d\s*°/i.test(step.text)) return null;
  if (step.kind !== 'oven' && step.minutes >= 60) return null; // a long braise is far past safe
  for (let s = step; (s = recipe.steps.find((x) => x.id === s.feeds)); ) if (COOKS_MEAT.test(s.text)) return null;
  return SAFE.find(([meat]) => foodsIn(recipe, step).some((name) => meat.test(name) && !NOT_MEAT.test(name)));
}

/** Up to `most` cooking terms from the step, explained: [{ term, text }]. */
export function explain(recipe, step, most = 3) {
  const found = [];
  const add = (table) => {
    for (const [words, term, text] of table) if (words.test(step.text)) found.push({ term, text });
  };
  const safe = meatToCheck(recipe, step);
  if (safe) found.push({ term: 'Safe to eat', text: `${capital(safe[2])}: ${safe[1]}°F (${Math.round(((safe[1] - 32) * 5) / 9)}°C) in the thickest part${safe[3] ? `, ${safe[3]}` : ''}. A thermometer is the surest way to tell.` });
  if (step.preheat && !/steel|stone/i.test(step.text)) found.push({ term: 'Heat the oven', text: 'Turn it on now so it’s fully hot in time. Set the rack in the middle unless the recipe says otherwise.' });
  add(HEATS);
  add(TERMS);
  return found.slice(0, most);
}

/** Names of the foods that go into a step, including through the steps before it. */
function foodsIn(recipe, step) {
  const names = new Set();
  const visit = (s) => {
    s.ingredients.forEach((id) => names.add(recipe.ingredients.find((i) => i.id === id)?.name ?? ''));
    recipe.steps.filter((x) => x.feeds === s.id).forEach(visit);
  };
  visit(step);
  return [...names];
}
