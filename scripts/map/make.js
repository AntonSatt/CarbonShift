// Draws the countries (Natural Earth, public domain) for the map of the web app, so that
// it needs no map library. Only needed when the borders or the size should change.
// Run from the repository root: npm install --prefix scripts/map && npm run map --prefix scripts/map
import { writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import countries from "i18n-iso-countries";
import { feature } from "topojson-client";
import { presimplify, simplify } from "topojson-simplify";
import { HEIGHT, WIDTH, project } from "../../src/carbonshift/web/static/geo.js";

const world = createRequire(import.meta.url)("world-atlas/countries-50m.json");
const ANTARCTICA = "010";

// How much each level leaves out, as the area of a corner in map units. The levels are
// for looking from far away, at a continent and up close, see LEVELS in map.js.
const LEVELS = [80, 3, 0.2];

// Borders are shared arcs. Projecting and simplifying those keeps neighbours together.
const { scale, translate } = world.transform;
const arcs = world.arcs.map((arc) => {
  let [x, y] = [0, 0];
  return arc.map(([dx, dy]) => {
    [x, y] = [x + dx, y + dy];
    const [px, py] = project(Math.min(85, Math.max(-85, y * scale[1] + translate[1])), x * scale[0] + translate[0]);
    return [px, Math.min(HEIGHT, Math.max(0, py))];
  });
});
const weighted = presimplify({ type: "Topology", objects: world.objects, arcs });

// Russia and Fiji cross the edge of the map. Let them go on past it instead of jumping back.
function whole(ring) {
  let shift = 0;
  return ring.map(([x, y], i) => {
    const step = i ? x - ring[i - 1][0] : 0;
    if (Math.abs(step) > WIDTH / 2) shift -= Math.sign(step) * WIDTH;
    return [x + shift, y];
  });
}
const area = (ring) => Math.abs(ring.reduce((sum, [x, y], i) => sum + x * ring.at(i - 1)[1] - ring.at(i - 1)[0] * y, 0) / 2);
const draw = (ring) => `M${ring.slice(0, -1).map((p) => p.map(Math.round).join(" ")).join("L")}Z`;

const drawn = LEVELS.map((least) => {
  const level = simplify(weighted, least);
  return feature(level, level.objects.countries).features.map(({ geometry }) => {
    const polygons = geometry.type === "Polygon" ? [geometry.coordinates] : geometry.coordinates;
    return polygons.flat().map(whole).filter((ring) => ring.length > 3 && area(ring) >= Math.max(20, least * 2));
  });
});

const result = world.objects.countries.geometries.flatMap(({ id, properties }, i) => {
  const points = drawn.at(-1)[i].flat();
  if (id === ANTARCTICA || !points.length) return [];
  const [xs, ys] = [points.map((p) => p[0]), points.map((p) => p[1])];
  return {
    code: countries.numericToAlpha2(id) ?? "",
    name: properties.name,
    box: [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)].map(Math.round),
    paths: drawn.map((level) => level[i].map(draw).join("")),
  };
});
writeFileSync(new URL("../../src/carbonshift/web/static/map.json", import.meta.url), JSON.stringify(result));
console.log(result.length, "countries, corners per level:", LEVELS.map((_, l) => result.reduce((n, c) => n + (c.paths[l].match(/[ML]/g)?.length ?? 0), 0)));
