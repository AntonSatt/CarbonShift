import { asText, byChoice, colour, dollars, isEU, kilometres, kilos, rank } from "./logic.js";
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

const [map, options] = await Promise.all([load("map.json"), load("api/options")]).catch((error) => {
  $("place").textContent = "The page could not load its data. Try again in a moment.";
  throw error;
});
const url = new URLSearchParams(location.search);
const state = {
  view: byChoice(url.get("view"), Object.keys(map.views)),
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
const carbon = (place) => place.total_carbon_kg_per_month;
const cost = (place) => place.cost_usd_per_month;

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
  const svg = ["svg", "path", "circle", "g", "text", "title"].includes(tag);
  const node = svg ? document.createElementNS("http://www.w3.org/2000/svg", tag) : document.createElement(tag);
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
  fillSelect($("region"), regions.map((r) => [r.region, `${r.name} (${r.region})`]), usualRegion, region);
  fillSelect($("type"), server_types.map((t) => [t.name, `${t.name}, ${t.vcpus} vCPU, ${t.memory_gb} GB`]), usualType, type);
}

function setUpForm() {
  fillSelect($("provider"), Object.entries(CLOUDS), url.get("provider"));
  fillProvider(url.get("region"), url.get("type"));
  fillSelect($("users"), [["", "Not specified"], ...[...cities.keys()].sort().map((c) => [c, c])], url.get("users"));
  for (const id of ["count", "cpu", "hours"]) if (url.has(id)) $(id).value = url.get(id);
  $("more-options").open = url.has("cpu") || url.has("hours");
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

function planRequest(signal) {
  const headers = { "Content-Type": "application/json" };
  return load("api/compare-plan", { method: "POST", headers, body: JSON.stringify(plan.plan), signal }).then((answer) => {
    const skipped = plan.addresses.length - answer.resource_count;
    $("plan-status").textContent =
      `${plan.name}: ${answer.resource_count} resources` + (skipped > 0 ? `, ${skipped} without own emissions or not supported` : "");
    return answer.comparison;
  });
}

// ---------- Calculation ----------

async function calculate() {
  if (!usesPlan() && !$("workload").checkValidity()) return;
  const query = new URLSearchParams({
    provider: $("provider").value,
    region: $("region").value,
    instance_type: $("type").value,
    count: $("count").value || 1,
    hours_per_month: $("hours").value || 730,
  });
  if ($("cpu").value) query.set("cpu_utilization_percent", $("cpu").value);

  request?.abort();
  request = new AbortController();
  try {
    const { signal } = request;
    result = await (usesPlan() ? planRequest(signal) : load(`api/compare?${query}`, { signal }));
  } catch (error) {
    if (error.name === "AbortError") return;
    $("headline").textContent = "That could not be calculated";
    $("place").textContent = error.message;
    return;
  }
  draw();
}

function choose(place) {
  state.chosen = place;
  if (result) draw();
}

const inCloud = (p) =>
  state.cloud === "All" || (state.cloud === EUROPEAN ? isEU(p.owner_country) : CLOUDS[p.provider] === state.cloud);

function draw() {
  saveToAddress();
  const today = result.current;
  const visible = map.views[state.view].places;
  const candidates = result.places.filter(
    (p) =>
      key(p) in visible &&
      (usesPlan() || cost(p) !== null) &&
      inCloud(p) &&
      (!$("eu").checked || isEU(p.country)),
  );
  const distance = distanceToUsers();
  if (!distance && state.sort === "Distance") state.sort = SORTS[0];
  choices("sort", distance ? [...SORTS, "Distance"] : SORTS);
  const { ranked, stay } = rank(today, candidates, state.sort, distance);
  ranking = ranked;
  const chosen = ranked.find((p) => key(p) === state.chosen);
  drawVerdict(today, chosen ?? ranked[0], chosen === undefined, stay);
  drawList(today, ranked, chosen ?? ranked[0]);
  drawMap(today, ranked, chosen ?? ranked[0]);
}

// ---------- Answer ----------

function drawVerdict(today, place, isAdvice, stay) {
  if (!place) {
    $("headline").textContent = "No other place matches";
    $("place").textContent = "Try another cloud or area.";
    for (const id of ["carbon-change", "carbon-note", "cost-change", "cost-note", "comment"]) $(id).textContent = "";
    return;
  }
  const type = usesPlan() ? "" : `, ${Object.values(place.instance_types)[0]}`;
  const where = `${CLOUDS[place.provider]} ${place.region}${type}`;
  $("headline").textContent = !isAdvice ? place.name : stay ? `Stay in ${today.name}` : `Move to ${place.name}`;
  $("place").textContent = isAdvice && stay ? `Closest alternative: ${place.name}, ${where}` : where;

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
  $("comment").textContent = (usesPlan() ? "Buckets, functions and traffic count with typical amounts. " : "") + (
    Math.abs(place.saved_carbon_kg) < SMALL_CARBON_KG
      ? "The carbon difference is small. Let cost and distance to your users decide."
      : `Emits ${kilos(carbon(place))} a month (${kilos(place.low_carbon_kg_per_month)} to ${kilos(place.high_carbon_kg_per_month)}), ${kilos(carbon(today))} today.`);
}

function change(id, value, format, smallest, note) {
  const none = Math.abs(value) < smallest;
  $(`${id}-change`).textContent = none ? "No change" : `${value < 0 ? "-" : "+"}${format(Math.abs(value))}`;
  $(`${id}-change`).className = none ? "" : value < 0 ? "better" : "worse";
  $(`${id}-note`).textContent = note;
}

const far = (km) => `${Math.round(km).toLocaleString("en")} km`;

function drawList(today, ranked, chosen) {
  $("found").textContent = `${ranked.length} places, ranked by`;
  const most = Math.max(...[today, ...ranked].map(carbon));
  const scroll = $("list").scrollTop;
  const distance = distanceToUsers();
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
      return element("li", {}, button);
    }),
  );
  $("list").scrollTop = scroll;
}

// ---------- Map ----------

function drawMap(today, ranked, chosen) {
  const view = map.views[state.view];
  const frame = $("map").getBoundingClientRect();
  const scale = Math[view.fill ? "max" : "min"](frame.width / map.width, frame.height / map.height) || 1;
  const px = 1 / scale; // one pixel on the screen, in map units
  $("map").setAttribute("viewBox", `0 0 ${map.width} ${map.height}`);
  $("map").setAttribute("preserveAspectRatio", view.fill ? "xMidYMid slice" : "xMidYMid meet");

  const land = view.land.map(([country, d]) => {
    // The US has many grids, so one colour for the country would mislead
    const known = country in options.country_intensity && country !== "US";
    const fill = known ? colour(options.country_intensity[country]) : "var(--land)";
    return element("path", { class: "country", d, fill, "fill-opacity": known ? 0.62 : 1 });
  });

  const at = (p) => p && view.places[key(p)];
  const [from, to] = [at(today), at(chosen)];
  const route = [];
  if (from && to) {
    const bend = [(from[0] + to[0]) / 2 + (to[1] - from[1]) * 0.18, (from[1] + to[1]) / 2 - (to[0] - from[0]) * 0.18];
    const d = `M${from}Q${bend} ${to}`;
    route.push(
      element("path", { d, fill: "none", stroke: "var(--page)", "stroke-width": 7 * px }),
      element("path", { d, fill: "none", stroke: "var(--ink)", "stroke-width": 3 * px, "stroke-dasharray": `${px} ${7 * px}`, "stroke-linecap": "round" }),
    );
  }

  const names = [];
  for (const [place, text] of [[today, `${today.name}, today`], [chosen, chosen?.name]]) {
    const spot = at(place);
    if (!spot) continue;
    const left = spot[0] > map.width * 0.75;
    names.push(
      element("text", {
        class: "name", x: spot[0] + (left ? -23 : 23) * px, y: spot[1] + 5 * px,
        "text-anchor": left ? "end" : "start", "font-size": 15 * px, "stroke-width": 5 * px,
      }, text),
    );
  }
  $("map").replaceChildren(...land, ...route, ...groups(today, ranked, chosen, at, 20 * px).reverse().map((g) => pin(g, today, chosen, px)), ...names);
}

// Regions too close to tell apart share a pin, led by the best ranked
function groups(today, ranked, chosen, at, distance) {
  const found = [];
  for (const place of new Set([chosen, today, ...ranked])) {
    const spot = at(place);
    if (!spot) continue;
    const near = place !== today && found.find((g) => g.places[0] !== today && Math.hypot(g.x - spot[0], g.y - spot[1]) < distance);
    if (near) near.places.push(place);
    else found.push({ x: spot[0], y: spot[1], places: [place] });
  }
  return found;
}

function pin({ x, y, places }, today, chosen, px) {
  const [best] = places;
  const special = best === today || best === chosen;
  const radius = (special ? 15 : places.length > 1 ? 12 : 9) * px;
  const grid = best.grid_intensity_gco2_per_kwh;
  const node = element(
    "g",
    { class: "pin" },
    element("title", {}, places.map((p) => `${p.name}, ${CLOUDS[p.provider]}`).join("\n")),
    element("circle", { cx: x, cy: y, r: radius, fill: best === today ? "var(--ink)" : colour(grid), stroke: special ? "var(--page)" : "#fff", "stroke-width": 2.5 * px }),
  );
  if (best === chosen) {
    node.append(element("circle", { cx: x, cy: y, r: radius + 3 * px, fill: "none", stroke: "var(--ink)", "stroke-width": 2.5 * px }));
  } else if (places.length > 1) {
    const dark = grid > 120 && grid < 330;
    node.append(element("text", { x, y: y + 4.5 * px, "font-size": 13 * px, fill: dark ? "#17201c" : "#fff" }, String(places.length)));
  }
  if (best !== today) {
    node.addEventListener("click", () => {
      choose(key(best));
      $("list").querySelector("[aria-current=true]")?.scrollIntoView({ block: "nearest" });
    });
  }
  return node;
}

// ---------- Start ----------

setUpForm();
choices("input", INPUTS);
$("plan-file").addEventListener("change", (event) => event.target.files[0] && openPlan(event.target.files[0]));
choices("view", Object.keys(map.views));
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
new ResizeObserver(() => result && draw()).observe($("map"));
calculate();
