// Decisions without a page, so they can be tested on their own

const EU = new Set("AT BE BG CY CZ DE DK EE ES FI FR GR HR HU IE IT LT LU LV MT NL PL PT RO SE SI SK".split(" "));
export const isEU = (country) => EU.has(country);

export const byChoice = (value, choices) => (choices.includes(value) ? value : choices[0]);

export const kilos = (value) => `${value < 9.95 ? value.toFixed(1) : Math.round(value).toLocaleString("en")} kg`;
export const dollars = (value) => `$${Math.round(value).toLocaleString("en")}`;

// Grid intensity from clean to dirty
const RAMP = [
  [0, [31, 140, 98]],
  [120, [142, 188, 110]],
  [260, [232, 200, 104]],
  [420, [206, 125, 58]],
  [700, [104, 50, 30]],
];
export function colour(intensity) {
  const end = Math.max(1, RAMP.findIndex(([at]) => intensity <= at));
  const upper = intensity > RAMP.at(-1)[0] ? RAMP.length - 1 : end;
  const [[low, from], [high, to]] = [RAMP[upper - 1], RAMP[upper]];
  const share = Math.min(1, Math.max(0, (intensity - low) / (high - low)));
  return `rgb(${from.map((v, i) => Math.round(v + (to[i] - v) * share)).join(" ")})`;
}

const carbon = (place) => place.total_carbon_kg_per_month;
const cost = (place) => place.cost_usd_per_month ?? Infinity;

// Best place first. "stay" when nothing beats today.
export function rank(today, places, sort) {
  const compare = { Balanced: balanced([today, ...places]), Carbon: by(carbon, cost), Cost: by(cost, carbon) }[sort];
  const ranked = [...places].sort(compare);
  return { ranked, stay: ranked.length === 0 || compare(today, ranked[0]) <= 0 };
}

const by = (first, second) => (a, b) => difference(first(a), first(b)) || difference(second(a), second(b));
const difference = (a, b) => (a === b ? 0 : a - b); // two unknown costs are equal

// Carbon and cost count the same, each measured from the best to the worst place
function balanced(places) {
  const position = (get) => {
    const values = places.map(get).filter(Number.isFinite);
    const [min, max] = [Math.min(...values), Math.max(...values)];
    return (place) => (max > min ? Math.min(1, (get(place) - min) / (max - min)) : 0);
  };
  const [carbonPosition, costPosition] = [position(carbon), position(cost)];
  const score = (place) => carbonPosition(place) + costPosition(place);
  return (a, b) => score(a) - score(b);
}
