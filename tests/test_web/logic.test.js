import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";

// The package has no package.json, so load the module by its text
const source = await readFile(new URL("../../src/carbonshift/web/static/logic.js", import.meta.url), "utf8");
const geoSource = await readFile(new URL("../../src/carbonshift/web/static/geo.js", import.meta.url), "utf8");
const { AREAS, HEIGHT, WIDTH, groups, inArea, kilometres, project } = await import(`data:text/javascript,${encodeURIComponent(geoSource)}`);
const planSource = await readFile(new URL("../../src/carbonshift/web/static/plan.js", import.meta.url), "utf8");
const { strip } = await import(`data:text/javascript,${encodeURIComponent(planSource)}`);
const { asText, byChoice, colour, isEU, kilos, rank } = await import(`data:text/javascript,${encodeURIComponent(source)}`);

const place = (name, carbon, cost) => ({ name, total_carbon_kg_per_month: carbon, cost_usd_per_month: cost });
const names = (answer) => answer.ranked.map((p) => p.name);
const today = place("today", 30, 100);
const clean = place("clean", 5, 110);
const cheap = place("cheap", 40, 50);
const good = place("good", 8, 70);

test("each ranking puts its own goal first", () => {
  assert.equal(names(rank(today, [cheap, clean, good], "Carbon"))[0], "clean");
  assert.equal(names(rank(today, [cheap, clean, good], "Cost"))[0], "cheap");
  assert.equal(names(rank(today, [cheap, clean, good], "Balanced"))[0], "good");
});

test("ranking by carbon never suggests more carbon because it is cheap", () => {
  assert.equal(rank(today, [place("almost", 30.1, 1)], "Carbon").stay, true);
});

test("cost breaks a tie in carbon", () => {
  assert.deepEqual(names(rank(today, [place("dear", 5, 90), place("fair", 5, 60)], "Carbon")), ["fair", "dear"]);
});

test("a place without a price comes last by cost", () => {
  assert.deepEqual(names(rank(today, [place("unknown", 1, null), cheap], "Cost")), ["cheap", "unknown"]);
});

test("stay when there is nothing else", () => assert.equal(rank(today, [], "Balanced").stay, true));

test("colours follow the grid and handle the ends", () => {
  assert.equal(colour(0), "rgb(31 140 98)");
  assert.equal(colour(700), "rgb(104 50 30)");
  assert.equal(colour(2000), "rgb(104 50 30)");
});

test("small helpers", () => {
  assert.equal(isEU("SE"), true);
  assert.equal(isEU("NO"), false);
  assert.equal(byChoice("nonsense", ["a", "b"]), "a");
  assert.equal(kilos(6.77), "6.8 kg");
  assert.equal(kilos(1234.5), "1,235 kg");
});

test("distance is known and counts when users are given", () => {
  const stockholm = { lat: 59.33, lon: 18.06 };
  const frankfurt = { lat: 50.11, lon: 8.68 };
  assert.ok(Math.abs(kilometres(stockholm, frankfurt) - 1180) < 30);
  const near = { near: 100, far: 9000, today: 500 };
  const places = [place("far", 5, 60), place("near", 6, 61)];
  const distance = (p) => near[p.name];
  assert.equal(names(rank(today, places, "Balanced"))[0], "far");
  assert.equal(names(rank(today, places, "Balanced", distance))[0], "near");
  assert.equal(names(rank(today, places, "Distance", distance))[0], "near");
});

test("the text for an AI has the figures, the range and the source", () => {
  const full = (p) => ({ ...p, provider: "aws", region: "r", instance_types: { a: "m5.large" }, low_carbon_kg_per_month: 1, high_carbon_kg_per_month: 50 });
  const text = asText({ workload: "12 x m5.large", today: full(today), places: [full(good), full(place("unsold", 1, null))], sources: "Grid X", link: "https://example.com/?a=1" });
  assert.match(text, /today \(aws r\), today \| m5\.large \| 30 kg \(1\.0 kg to 50 kg\) \| \$100/);
  assert.match(text, /no comparable price/);
  assert.match(text, /Grid X/);
  assert.match(text, /example\.com/);
});

const FIELDS = ["instance_type", "root_block_device", "volume_size"];
const SECRET = { instance_type: "m5.large", user_data: "PASSWORD=hunter2", tags: { Name: "payroll" }, arn: "arn:aws:123456789012", root_block_device: [{ volume_size: 50, kms_key_id: "key" }] };

test("only allowed fields leave the browser", () => {
  const file = {
    format_version: "1.2",
    variables: { region: { value: "eu-north-1" }, db_password: { value: "hunter2" } },
    planned_values: {
      root_module: {
        resources: [{ address: "aws_instance.payroll", mode: "managed", type: "aws_instance", values: SECRET }],
        child_modules: [{ resources: [{ address: "module.x.random_password.p", type: "random_password", values: { result: "hunter2" } }] }],
      },
    },
    configuration: { provider_config: { aws: { expressions: { region: { references: ["var.region"] }, access_key: { constant_value: "AKIA" } } } } },
  };
  const { plan, count } = strip(JSON.stringify(file), FIELDS);
  assert.equal(count, 1);
  assert.doesNotMatch(JSON.stringify(plan), /hunter2|payroll|123456789012|AKIA|key/);
  assert.deepEqual(plan.planned_values.root_module.resources[0].values, { instance_type: "m5.large", root_block_device: [{ volume_size: 50 }] });
  assert.equal(plan.configuration.provider_config.aws.expressions.region.constant_value, "eu-north-1");
});

test("a state file works too, without its secrets", () => {
  const state = { version: 4, outputs: { password: { value: "hunter2" } }, resources: [{ mode: "managed", type: "aws_instance", name: "payroll", instances: [{ attributes: SECRET }] }, { mode: "data", type: "aws_ami", name: "x", instances: [{}] }] };
  const { plan, count } = strip(JSON.stringify(state), FIELDS);
  assert.equal(count, 1);
  assert.doesNotMatch(JSON.stringify(plan), /hunter2|payroll/);
});

test("other files get an explanation", () => {
  for (const text of ["not json", "[]", "null", "{}"]) assert.throws(() => strip(text, FIELDS), /terraform show/);
});

test("every region is on the map and in an area", async () => {
  const regions = JSON.parse(await readFile(new URL("../../src/carbonshift/core/data/region_locations.json", import.meta.url)));
  for (const place of Object.values(regions).flatMap((r) => Object.values(r))) {
    const [x, y] = project(place.lat, place.lon);
    assert.ok(x > 0 && x < WIDTH && y > 0 && y < HEIGHT, place.name);
    assert.ok(inArea(place, "World"), place.name);
  }
  assert.ok(inArea(regions.aws["eu-north-1"], "Europe"));
  assert.ok(!inArea(regions.aws["us-east-1"], "Europe"));
  assert.ok(Object.keys(AREAS).includes("Americas"));
});

test("close places share a dot, but never with today", () => {
  const at = (x, extra) => ({ x, y: 0, ...extra });
  assert.deepEqual(groups([at(0), at(10), at(100)], 20).map((g) => g.length), [2, 1]);
  assert.deepEqual(groups([at(0, { alone: true }), at(10)], 20).map((g) => g.length), [1, 1]);
});
