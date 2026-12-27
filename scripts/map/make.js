// Projects countries (Natural Earth, public domain) and cloud regions to flat SVG
// coordinates, so the web app can show a map without a map library.
// Run from the repository root: npm install --prefix scripts/map && npm run map --prefix scripts/map
import { readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { geoConicConformal, geoConicEqualArea, geoNaturalEarth1, geoPath } from "d3-geo";
import { feature } from "topojson-client";
import countries from "i18n-iso-countries";

const require = createRequire(import.meta.url);
const root = new URL("../../src/carbonshift/", import.meta.url);
const locations = JSON.parse(readFileSync(new URL("core/data/region_locations.json", root)));
const WIDTH = 900;
const HEIGHT = 760;
const ANTARCTICA = "010";

const corners = (west, south, east, north) => ({
  type: "MultiPoint",
  coordinates: [[west, south], [west, north], [east, south], [east, north], [(west + east) / 2, north]],
});

const views = {
  Europe: {
    projection: geoConicConformal().rotate([-10, 0]).center([0, 52]).parallels([40, 65]),
    area: corners(-9, 37, 29, 66),
    detail: "50m",
    fill: true, // may crop the edges to fill the frame
  },
  "North America": {
    projection: geoConicEqualArea().rotate([96, 0]).center([0, 42]).parallels([30, 55]),
    area: corners(-122, 20, -72, 53),
    detail: "110m",
    fill: false,
  },
  World: {
    projection: geoNaturalEarth1().rotate([-20, 0]),
    area: corners(-125, -45, 180, 68),
    detail: "110m",
    fill: false,
  },
};

const result = { width: WIDTH, height: HEIGHT, views: {} };
for (const [name, { projection, area, detail, fill }] of Object.entries(views)) {
  projection
    .fitExtent([[40, 40], [WIDTH - 40, HEIGHT - 40]], area)
    .clipExtent([[-60, -60], [WIDTH + 60, HEIGHT + 60]])
    .precision(0.6);
  const path = geoPath(projection).digits(0);
  const world = require(`world-atlas/countries-${detail}.json`);

  const land = [];
  for (const country of feature(world, world.objects.countries).features) {
    if (country.id === ANTARCTICA) continue;
    // Drop islands too small to see
    const shape = (path(country) ?? "").split("M").filter((s) => s.split("L").length > 3);
    if (shape.length) land.push([countries.numericToAlpha2(country.id) ?? "", `M${shape.join("M")}`]);
  }

  const places = {};
  for (const [provider, regions] of Object.entries(locations)) {
    for (const [region, { lat, lon }] of Object.entries(regions)) {
      const [x, y] = projection([lon, lat]) ?? [-1, -1];
      if (x > 5 && x < WIDTH - 5 && y > 5 && y < HEIGHT - 5) {
        places[`${provider}/${region}`] = [Math.round(x), Math.round(y)];
      }
    }
  }
  result.views[name] = { fill, land, places };
}
writeFileSync(new URL("web/static/map.json", root), JSON.stringify(result));
