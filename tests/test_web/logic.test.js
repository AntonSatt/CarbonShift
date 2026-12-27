import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";

// The package has no package.json, so load the module by its text
const source = await readFile(new URL("../../src/carbonshift/web/static/logic.js", import.meta.url), "utf8");
const { asText, byChoice, colour, isEU, kilometres, kilos, rank } = await import(`data:text/javascript,${encodeURIComponent(source)}`);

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
  assert.match(text, /not sold there/);
  assert.match(text, /Grid X/);
  assert.match(text, /example\.com/);
});
