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

export const carbon = (place) => place.total_carbon_kg_per_month;
export const cost = (place) => place.cost_usd_per_month; // null when it has no price
const costOrLast = (place) => cost(place) ?? Infinity;

// Best place first. "stay" when nothing beats today. "distance" counts too when it is given.
export function rank(today, places, sort, distance) {
  const goals = distance ? [carbon, costOrLast, distance] : [carbon, costOrLast];
  const order = {
    Balanced: () => balanced([today, ...places], goals),
    Carbon: () => by(carbon, costOrLast),
    Cost: () => by(costOrLast, carbon),
    Distance: () => by(distance ?? carbon, carbon),
  }[sort]();
  const ranked = [...places].sort(order);
  return { ranked, stay: ranked.length === 0 || order(today, ranked[0]) <= 0 };
}

const by = (first, second) => (a, b) => difference(first(a), first(b)) || difference(second(a), second(b));
const difference = (a, b) => (a === b ? 0 : a - b); // two unknown costs are equal

// All goals count the same, each measured from the best to the worst place
function balanced(places, goals) {
  const positions = goals.map((get) => {
    const values = places.map(get).filter(Number.isFinite);
    const [min, max] = [Math.min(...values), Math.max(...values)];
    return (place) => (max > min ? Math.min(1, (get(place) - min) / (max - min)) : 0);
  });
  const score = (place) => positions.reduce((sum, position) => sum + position(place), 0);
  return (a, b) => score(a) - score(b);
}

// Great circle distance between two points with lat and lon
export function kilometres(a, b) {
  const rad = (degrees) => (degrees * Math.PI) / 180;
  const h =
    Math.sin(rad(b.lat - a.lat) / 2) ** 2 +
    Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(rad(b.lon - a.lon) / 2) ** 2;
  return 2 * 6371 * Math.asin(Math.sqrt(h));
}

// The comparison as text, for an AI assistant or a colleague
export function asText({ workload, today, places, users, distance, sources, link }) {
  const row = (place, note = "") => {
    const cells = [
      `${place.name} (${place.provider} ${place.region})${note}`,
      [...new Set(Object.values(place.instance_types))].join(", "),
      `${kilos(place.total_carbon_kg_per_month)} (${kilos(place.low_carbon_kg_per_month)} to ${kilos(place.high_carbon_kg_per_month)})`,
      place.cost_usd_per_month === null ? "no comparable price" : dollars(place.cost_usd_per_month),
    ];
    if (distance) cells.push(`${Math.round(distance(place))} km`);
    return `| ${cells.join(" | ")} |`;
  };
  const head = ["Place", "Server", "CO2e per month (range)", "Cost per month"];
  if (distance) head.push(`Distance to ${users}`);
  return [
    "Help me decide where to run these servers. Use the figures below, and do not invent others.",
    "Say when a difference is too small to matter, and which things to check before a move, such as databases, data transfer and data rules.",
    "",
    `Workload: ${workload}`,
    "",
    `| ${head.join(" | ")} |`,
    `|${" --- |".repeat(head.length)}`,
    row(today, ", today"),
    ...places.slice(0, 8).map((place) => row(place)),
    "",
    "The figures are estimates. The range covers unknown CPU load and rough manufacturing data.",
    `Sources: ${sources}. Calculated by CarbonShift: ${link}`,
  ].join("\n");
}
