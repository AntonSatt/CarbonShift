import { AREAS, inArea, kilometres } from "./geo.js";
import { asText, byChoice, carbon, colour, cost, dollars, isEU, kilos, rank } from "./logic.js";
import { createMap } from "./map.js";
import { strip } from "./plan.js";

const $ = (id) => document.getElementById(id);
const CLOUDS = { aws: "AWS", azure: "Azure", gcp: "Google", scaleway: "Scaleway", ovhcloud: "OVHcloud" };
const EUROPEAN = "European";
const CLOUD_CHOICES = ["All", "AWS", "Azure", "Google", EUROPEAN];
const SORTS = ["Balanced", "Carbon", "Cost"];
const INPUTS = ["Servers", "Terraform plan"];
const SMALL_CARBON_KG = 5;
const DEFAULTS = {
  aws: ["eu-central-1", "m5.large"],
  azure: ["germanywestcentral", "Standard_D2s_v5"],
  gcp: ["europe-west3", "e2-standard-2"],
  scaleway: ["pl-waw", "POP2-2C-8G"],
  ovhcloud: ["DE", "b3-8"],
};

const [countries, options] = await Promise.all([load("map.json"), load("api/options")]).catch((error) => {
  $("place").textContent = "The page could not load its data. Try again in a moment.";
  throw error;
});
const url = new URLSearchParams(location.search);
const state = {
  view: byChoice(url.get("view"), Object.keys(AREAS)),
  cloud: byChoice(url.get("compare"), CLOUD_CHOICES),
  sort: byChoice(url.get("sort"), [...SORTS, "Distance"]),
  chosen: url.get("place"),
  input: INPUTS[0],
};
let plan; // the stripped Terraform plan and what the file is called
let ranking = []; // the places in the list, best first
let result; // the latest answer from the engine
let request; // the one in progress, so that an older answer never replaces a newer one

async function load(address, extra) {
  const response = await fetch(address, extra);
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(typeof body.detail === "string" ? body.detail : "Check the values above.");
  }
  return body;
}

const key = (place) => `${place.provider}/${place.region}`;

// Where every region is, and one point per city for the choice of users
const locations = new Map();
const cities = new Map();
for (const [provider, { regions }] of Object.entries(options.providers)) {
  for (const region of regions) {
    locations.set(`${provider}/${region.region}`, region);
    cities.set(region.name, region);
  }
}
function distanceToUsers() {
  const users = cities.get($("users").value);
  return users && ((place) => kilometres(users, locations.get(key(place))));
}

function element(tag, attributes = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  node.append(...children);
  return node;
}

// ---------- Form ----------

// Picks the last of the wanted values that exists
function fillSelect(select, items, ...wanted) {
  select.replaceChildren(...items.map(([value, text]) => new Option(text, value)));
  for (const value of wanted) if (items.some(([known]) => known === value)) select.value = value;
}

function fillProvider(region, type) {
  const [usualRegion, usualType] = DEFAULTS[$("provider").value];
  const { regions, server_types } = options.providers[$("provider").value];
  fillSelect($("region"), regions.map((r) => [r.region, `${r.name}, ${r.region}`]), usualRegion, region);
  fillSelect($("type"), server_types.map((t) => [t.name, `${t.name} (${t.vcpus} vCPU, ${t.memory_gb} GB)`]), usualType, type);
}

function setUpForm() {
  fillSelect($("provider"), Object.entries(CLOUDS), url.get("provider"));
  fillProvider(url.get("region"), url.get("type"));
  fillSelect($("users"), [["", "Not specified"], ...[...cities.keys()].sort().map((c) => [c, c])], url.get("users"));
  for (const id of ["count", "cpu", "hours"]) if (url.has(id)) $(id).value = url.get(id);
  $("more-options").open = ["users", "cpu", "hours"].some((id) => url.has(id));
  $("eu").checked = url.has("eu");

  $("workload").addEventListener("submit", (event) => event.preventDefault());
  let wait;
  $("workload").addEventListener("input", (event) => {
    if (event.target.id === "provider") fillProvider();
    if (event.target.tagName === "SELECT") state.chosen = null;
    clearTimeout(wait);
    wait = setTimeout(calculate, 200);
  });
  $("eu").addEventListener("change", () => choose(null));
}

function choices(id, values) {
  $(id).replaceChildren(
    ...values.map((value) => {
      const button = element("button", { type: "button", "aria-pressed": value === state[id] }, value);
      button.addEventListener("click", () => {
        state[id] = value;
        choices(id, values);
        if (id === "input") return changeInput();
        $(id).children[values.indexOf(value)].focus();
        if (id === "view") map.goTo(value);
        choose(null);
      });
      return button;
    }),
  );
}

function saveToAddress() {
  const query = new URLSearchParams();
  for (const id of ["provider", "region", "type", "count"]) query.set(id, $(id).value);
  if ($("cpu").value) query.set("cpu", $("cpu").value);
  if ($("hours").value !== "730") query.set("hours", $("hours").value);
  if ($("users").value) query.set("users", $("users").value);
  if ($("eu").checked) query.set("eu", "1");
  if (state.view !== "Europe") query.set("view", state.view);
  if (state.cloud !== "All") query.set("compare", state.cloud);
  if (state.sort !== "Balanced") query.set("sort", state.sort);
  if (state.chosen) query.set("place", state.chosen);
  history.replaceState(null, "", `?${query}`);
}

// ---------- Terraform plan ----------

const usesPlan = () => state.input === INPUTS[1];

function changeInput() {
  state.chosen = null;
  $("plan").hidden = !usesPlan();
  $("workload").hidden = usesPlan();
  $("copy").hidden = usesPlan(); // the plan is not in the address
  if (!usesPlan() || plan) calculate();
}

async function openPlan(file) {
  try {
    plan = { name: file.name, ...strip(await file.text(), options.plan_fields) };
  } catch (error) {
    plan = undefined;
    $("plan-status").textContent = error.message;
    return;
  }
  state.chosen = null;
  $("plan-status").textContent = `${file.name}: calculating`;
  calculate();
}

async function comparePlan(signal) {
  const headers = { "Content-Type": "application/json" };
  const body = JSON.stringify(plan.plan);
  const { resource_count: used, comparison } = await load("api/compare-plan", { method: "POST", headers, body, signal });
  const skipped = plan.count - used;
  $("plan-status").textContent =
    `${plan.name}: ${used} resources` + (skipped > 0 ? `, ${skipped} without own emissions or not supported` : "");
  return comparison;
}

// ---------- Calculation ----------

async function calculate() {
  if (!usesPlan() && !$("workload").checkValidity()) return;
  request?.abort();
  request = new AbortController();
  try {
    result = await (usesPlan() ? comparePlan : compareServers)(request.signal);
  } catch (error) {
    if (error.name === "AbortError") return;
    $("kind").textContent = "Something is wrong";
    $("headline").textContent = "That could not be calculated";
    $("place").textContent = error.message;
    return;
  }
  draw();
}

function compareServers(signal) {
  const query = new URLSearchParams({
    provider: $("provider").value,
    region: $("region").value,
    instance_type: $("type").value,
    count: $("count").value || 1,
    hours_per_month: $("hours").value || 730,
  });
  if ($("cpu").value) query.set("cpu_utilization_percent", $("cpu").value);
  return load(`api/compare?${query}`, { signal });
}

function choose(place) {
  state.chosen = place;
  if (!place) $("list").scrollTop = 0;
  if (result) draw();
}

const inCloud = (p) =>
  state.cloud === "All" || (state.cloud === EUROPEAN ? isEU(p.owner_country) : CLOUDS[p.provider] === state.cloud);

function draw() {
  saveToAddress();
  const today = result.current;
  const matching = result.places.filter(
    (p) => (usesPlan() || cost(p) !== null) && inCloud(p) && (!$("eu").checked || isEU(p.country)),
  );
  const inside = (p) => inArea(locations.get(key(p)), state.view);
  const distance = distanceToUsers();
  if (!distance && state.sort === "Distance") state.sort = SORTS[0];
  choices("sort", distance ? [...SORTS, "Distance"] : SORTS);
  const { ranked, stay } = rank(today, matching.filter(inside), state.sort, distance);
  ranking = ranked;
  const chosen = ranked.find((p) => key(p) === state.chosen);
  const shown = chosen ?? ranked[0];
  drawVerdict(today, shown, !chosen, stay);
  drawList(today, ranked, shown);
  drawMap(today, ranked, matching.filter((p) => !inside(p)), shown);
}

// ---------- Answer ----------

function drawVerdict(today, place, isAdvice, stay) {
  if (!place) {
    $("kind").textContent = "Nothing to compare with";
    $("headline").textContent = "No other place matches";
    $("place").textContent = "Try another cloud or area.";
    for (const id of ["carbon-change", "carbon-note", "cost-change", "cost-note", "comment"]) $(id).textContent = "";
    return;
  }
  const type = usesPlan() ? "" : `, ${Object.values(place.instance_types)[0]}`;
  const where = `${CLOUDS[place.provider]} ${place.region}${type}`;
  const country = nameOf.of(place.country);
  $("kind").textContent = !isAdvice ? "The place you chose" : stay ? "You are already in the best place" : "Best place for you";
  $("headline").textContent = isAdvice && stay ? `Stay in ${today.name}` : `${place.name}, ${country}`;
  $("place").textContent = isAdvice && stay ? `Next best: ${place.name}, ${country}, ${where}` : where;

  const distance = distanceToUsers();
  if (distance) $("place").textContent += `, ${far(distance(place))} from ${$("users").value}`;

  const less = -place.saved_carbon_percent;
  change("carbon", -place.saved_carbon_kg, kilos, 0.05, `CO2e a month, ${Math.abs(Math.round(less))}% ${less > 0 ? "more" : "less"}`);
  if (place.saved_cost_usd === null) {
    $("cost-change").textContent = cost(place) === null ? "Unknown cost" : dollars(cost(place));
    $("cost-change").className = "";
    $("cost-note").textContent = usesPlan()
      ? `No comparable price for ${place.no_price_for.length} of the resources`
      : `a month. ${$("type").value} is not sold in ${today.name}.`;
  } else {
    change("cost", -place.saved_cost_usd, dollars, 1, "a month");
  }
  const range = `${kilos(place.low_carbon_kg_per_month)} to ${kilos(place.high_carbon_kg_per_month)}`;
  $("comment").textContent =
    Math.abs(place.saved_carbon_kg) < SMALL_CARBON_KG
      ? "The carbon difference is small. Let cost and distance to your users decide."
      : `Emits ${kilos(carbon(place))} a month (${range}), ${kilos(carbon(today))} today.`;
  if (usesPlan()) $("comment").textContent += " Buckets, functions and traffic count with typical amounts.";
}

function change(id, value, format, smallest, note) {
  const text = (v) => (Math.abs(v) < smallest ? "No change" : `${v < 0 ? "-" : "+"}${format(Math.abs(v))}`);
  $(`${id}-change`).className = Math.abs(value) < smallest ? "" : value < 0 ? "better" : "worse";
  $(`${id}-note`).textContent = note;
  count($(`${id}-change`), value, text);
}

// Runs the number to its new value, so that it is clear what changed
const calm = matchMedia("(prefers-reduced-motion: reduce)");
const counting = new WeakMap();
function count(node, value, text) {
  const { shown = value, frame } = counting.get(node) ?? {};
  cancelAnimationFrame(frame);
  if (calm.matches || document.hidden || shown === value) {
    node.textContent = text(value);
    return counting.set(node, { shown: value });
  }
  const begun = performance.now();
  const step = (now) => {
    const t = Math.min(1, Math.max(0, now - begun) / 400);
    const current = t === 1 ? value : shown + (value - shown) * (1 - (1 - t) ** 3);
    node.textContent = text(current);
    counting.set(node, { shown: current, frame: t < 1 ? requestAnimationFrame(step) : 0 });
  };
  step(begun);
}

const far = (km) => `${Math.round(km).toLocaleString("en")} km`;

function drawList(today, ranked, chosen) {
  $("found").textContent = `${ranked.length} places, ranked by`;
  const most = Math.max(...[today, ...ranked].map(carbon));
  const scroll = $("list").scrollTop;
  const distance = distanceToUsers();
  const before = new Map([...$("list").children].map((row) => [row.dataset.key, row.getBoundingClientRect().top]));
  $("list").replaceChildren(
    ...[today, ...ranked].map((p) => {
      const isToday = p === today;
      const saved = p.saved_cost_usd;
      const difference = isToday || saved === null ? "" : Math.abs(saved) < 1 ? "same" : `${saved > 0 ? "-" : "+"}${dollars(Math.abs(saved))}`;
      const button = element(
        "button",
        { type: "button", "aria-current": p === chosen },
        element("b", {}, isToday ? `${p.name}, today` : p.name),
        element("b", { class: "number" }, kilos(carbon(p))),
        element("b", { class: "number" }, cost(p) === null ? "-" : dollars(cost(p))),
        element("small", {}, `${CLOUDS[p.provider]} ${p.region}${distance ? `, ${far(distance(p))}` : ""}`),
        element("small", { class: "number" }, `${p.grid_intensity_gco2_per_kwh} g/kWh`),
        element("small", { class: "number" }, difference),
        element("i", { style: `width:${Math.max(2, (carbon(p) / most) * 100)}%;background:${colour(p.grid_intensity_gco2_per_kwh)}` }),
      );
      if (!isToday) button.addEventListener("click", () => choose(key(p)));
      return element("li", { "data-key": key(p) }, button);
    }),
  );
  $("list").scrollTop = scroll;
  if (calm.matches) return;
  for (const row of $("list").children) {
    const moved = (before.get(row.dataset.key) ?? NaN) - row.getBoundingClientRect().top;
    if (moved && Math.abs(moved) < 1000) row.animate({ transform: [`translateY(${moved}px)`, "none"] }, { duration: 300, easing: "ease-out" });
  }
}

// ---------- Map ----------

const nameOf = new Intl.DisplayNames("en", { type: "region" });
// The US has many grids, so one colour for the country would mislead
const gridOf = (country) => (country === "US" ? undefined : options.country_intensity[country]);

const map = createMap($("map"), {
  countries,
  colourOf: (country) => gridOf(country) && colour(gridOf(country)),
  describe: ({ code, name }) =>
    code === "US" ? `${name}: many grids, see the dots` : gridOf(code) ? `${name}: ${Math.round(gridOf(code))} g/kWh` : `${name}: no data`,
  choose(place) {
    if (!inArea(locations.get(key(place)), state.view)) {
      state.view = "World";
      choices("view", Object.keys(AREAS));
    }
    choose(key(place));
    $("list").querySelector("[aria-current=true]")?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  },
});

function drawMap(today, ranked, others, shown) {
  const spot = (place, role) => {
    const { lat, lon } = locations.get(key(place));
    const grid = place.grid_intensity_gco2_per_kwh;
    const label = `${place.name}, ${CLOUDS[place.provider]}: ${kilos(carbon(place))}, ${cost(place) === null ? "no price" : dollars(cost(place))}`;
    return { place, role, lat, lon, label, name: place.name, colour: colour(grid), dark: grid <= 120 || grid >= 330 };
  };
  map.show([
    ...(shown ? [spot(shown, "chosen")] : []),
    spot(today, "today"),
    ...ranked.filter((p) => p !== shown).map((p) => spot(p)),
    ...others.map((p) => ({ ...spot(p), faded: true })),
  ]);
}

// ---------- Start ----------

setUpForm();
choices("input", INPUTS);
$("plan-file").addEventListener("change", (event) => event.target.files[0] && openPlan(event.target.files[0]));
choices("view", Object.keys(AREAS));
map.goTo(state.view);
$("zoom-in").addEventListener("click", () => map.zoom(1.8));
$("zoom-out").addEventListener("click", () => map.zoom(1 / 1.8));
$("zoom-reset").addEventListener("click", () => map.goTo(state.view));
choices("cloud", CLOUD_CHOICES);
$("ramp").style.background = `linear-gradient(90deg, ${[0, 120, 260, 420, 700].map((g) => `${colour(g)} ${g / 7}%`)})`;
const grid = options.grid_data;
$("sources").append(
  "Grid: ", element("a", { href: grid.url }, `${grid.name}, ${grid.year}`),
  " (", element("a", { href: "https://opendatacommons.org/licenses/odbl/1-0/" }, "ODbL"), "). Prices: Linux servers on demand, without tax. ",
  ...Object.values(options.server_prices).flatMap((source, i) => [
    i ? ", " : "", element("a", { href: source.url }, source.name), source.retrieved ? ` ${source.retrieved}` : "",
  ]),
  ".",
);
$("show-all").addEventListener("click", () => {
  $("show-all").textContent = $("list").classList.toggle("all") ? "Show fewer" : "Show all places";
});
function copyButton(id, text) {
  const label = $(id).textContent;
  $(id).addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(text());
      $(id).textContent = "Copied";
    } catch {
      $(id).textContent = "Copying was blocked";
    }
    setTimeout(() => ($(id).textContent = label), 2500);
  });
}
copyButton("copy", () => location.href);
copyButton("copy-ai", () =>
  asText({
    workload: usesPlan()
      ? `the Terraform plan ${plan.name}, with these types: ${Object.values(result.current.instance_types).join(", ")}`
      : `${$("count").value} x ${$("type").value} on ${CLOUDS[$("provider").value]}, ${$("hours").value || 730} hours a month, ` +
      `CPU load ${$("cpu").value ? `${$("cpu").value}%` : "unknown"}. Ranked by: ${state.sort.toLowerCase()}`,
    today: result.current,
    places: ranking,
    users: $("users").value,
    distance: distanceToUsers(),
    sources: $("sources").textContent.trim().replace(/\.$/, ""),
    link: location.href,
  }),
);
calculate();
