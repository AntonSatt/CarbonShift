import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";

// The package has no package.json, so load the module by its text
const source = await readFile(new URL("../../src/carbonshift/web/static/logic.js", import.meta.url), "utf8");
const { byChoice, colour, isEU, kilos, rank } = await import(`data:text/javascript,${encodeURIComponent(source)}`);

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
