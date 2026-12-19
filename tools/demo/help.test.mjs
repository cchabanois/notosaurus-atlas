// The editor's help (help.js): node --test tools/demo/help.test.mjs (tests/test_docs.py runs it)
import { test } from "node:test";
import assert from "node:assert/strict";
import { Worker } from "node:worker_threads";
import { where, keysOf, helpAt, completeAt, rowOf } from "./help.js";

const params = [
  { names: ["countries"], takes: "ISO codes (`\"ESP\"`)", draws: "the countries" },
  { names: ["routes"], takes: "`(legend: …, places: (…), by: \"sea\" or \"land\")`", draws: "an arrowed line" },
  { names: ["points", "lines"], takes: "`(name: …, at: (lat, lon))`; `(name: …, through: (…), style: \"wall\")`", draws: "what the atlas lacks" },
  { names: ["pole"], takes: "`\"north\"` or `\"south\"`", draws: "a map centred on the pole" },
  { names: ["circles"], takes: "`(values: (\"Tokyo\": 37.4, …), unit: \"million people\")`", draws: "proportional circles" },
  { names: ["labels"], takes: "`auto`, `true`, `false`, or each kind's `(countries: …, reliefs: …)`", draws: "the names written" },
  { names: ["flows"], takes: "`(from: …, to: …, legend: …)`, an end of several places `(places: (…), name: \"…\")`", draws: "curved arrows" },
  { names: ["icon-set"], takes: "`auto`, `none`, or your function", draws: "the points' icons" },
];
const code = `#import "@preview/notosaurus-atlas:0.30.0": map
// map(pole: none) in a comment
#map(
  countries: ("France", "Spain"),
  routes: ((legend: "Through Suez", places: ("Marseille", "Suez Canal"), by: "sea"),),
  lines: ((name: "Wall", through: ((1, 2), (3, 4))),),
  pole: "north",
)
After map(…): routes: no help`;
const at = s => code.indexOf(s);

test("where: in map(…), its parameter, its key", () => {
  assert.equal(where(code, at("countries")).depth, 0);
  assert.deepEqual([where(code, at('"Spain"') + 1).param, where(code, at('"Spain"') + 1).string], ["countries", true]);
  const marseille = where(code, at("Marseille"));
  assert.deepEqual([marseille.depth, marseille.param], [3, "routes"]);
  assert.equal(where(code, at("After")), null);
  assert.equal(where(code, at("pole: none") + 1), null);
});

test("keysOf: a parameter's keys, each of a row's two its own", () => {
  assert.deepEqual(keysOf(rowOf(params, "routes"), "routes"), ["legend", "places", "by"]);
  assert.deepEqual(keysOf(rowOf(params, "lines"), "lines"), ["name", "through", "style"]);
  assert.deepEqual(keysOf(rowOf(params, "points"), "points"), ["name", "at"]);
  assert.deepEqual(keysOf(rowOf(params, "countries"), "countries"), []);
});

test("helpAt: a parameter, a key of it, map; nothing in strings, comments or after map(…)", () => {
  assert.equal(helpAt(code, at("routes:") + 2, params).row.names[0], "routes");
  const places = helpAt(code, at("places:") + 1, params);
  assert.deepEqual([places.name, places.of], ["places", "routes"]);
  assert.equal(helpAt(code, at("through:") + 1, params).of, "lines");
  assert.equal(helpAt(code, at("#map(") + 2, params).map, true);
  assert.equal(helpAt(code, at("routes: no") + 1, params), null);
  assert.equal(helpAt(code, at("pole: none") + 1, params), null);
  assert.equal(helpAt(code, at("Marseille") + 1, params), null);
});

test("completeAt: parameters, a dictionary's keys, few values", () => {
  const text = "#map(\n  rou";
  const found = completeAt(text, text.length, params);
  assert.equal(found.from, text.length - 3);
  assert.ok(found.options.some(o => o.label === "routes" && o.apply === "routes: "));
  assert.equal(completeAt("#map(\n  ", 8, params), null);
  assert.ok(completeAt("#map(\n  ", 8, params, true).options.length > 0);
  const keys = completeAt("#map(routes: ((le", 17, params);
  assert.deepEqual(keys.options.map(o => o.label), ["legend", "places", "by"]);
  const by = completeAt('#map(routes: ((legend: "A", by: "s', 34, params);
  assert.deepEqual(by.options.map(o => o.label), ['"sea"', '"land"']);
  assert.equal(by.from, 32);
  const closed = '#map(pole: "n")';
  assert.deepEqual([completeAt(closed, 13, params).from, completeAt(closed, 13, params).to], [11, 14]);
  assert.deepEqual(completeAt("#map(pole: ", 11, params).options.map(o => o.label), ['"north"', '"south"']);
  assert.equal(completeAt('#map(countries: ("Fr', 20, params), null);
});

test("where: ends when the code starts with map(…) closed before pos", async () => {
  // (in a worker: a where() that never ends stops it, never this test; a second at most)
  const worker = new Worker(
    `const { parentPort } = require("node:worker_threads");
    import(${JSON.stringify(new URL("./help.js", import.meta.url).href)}).then(m => parentPort.postMessage(m.where("map(pole: none) x", 17)));`,
    { eval: true },
  );
  const result = await Promise.race([
    new Promise(ok => worker.once("message", ok)),
    new Promise(ok => setTimeout(() => ok("never ended"), 1000)),
  ]);
  await worker.terminate();
  assert.equal(result, null);
});

test("completeAt: one dictionary's keys (circles, labels), labels' values, a flow's end's keys", () => {
  const keys = (text, explicit = false) => completeAt(text, text.length, params, explicit)?.options.map(o => o.label) ?? null;
  assert.deepEqual(keys("#map(circles: (va"), ["values", "unit"]);
  assert.deepEqual(keys('#map(circles: (values: population("Paris"), un'), ["values", "unit"]);
  assert.deepEqual(keys("#map(labels: (rel"), ["countries", "reliefs"]);
  assert.deepEqual(keys("#map(labels: (reliefs: "), ["auto", "true", "false", "\"numbers\""]);
  assert.deepEqual(keys("#map(flows: ((fr"), ["from", "to", "legend"]);
  assert.deepEqual(keys('#map(flows: ((from: (pl'), ["places", "name"]);
  assert.deepEqual(keys('#map(flows: ((from: "Lyon", to: (places: ("A", "B"), na'), ["places", "name"]);
  // (a list's dictionaries' keys only in their dictionaries: none in routes' list itself)
  assert.equal(keys("#map(routes: (le"), null);
  assert.equal(keys("#map(circles: (values: (Pa"), null);
});

test("completeAt: the few values a key takes wherever it is (color, style, by, an icon), north, icon-set", () => {
  const values = (text, extra = {}) => completeAt(text, text.length, params, false, extra)?.options.map(o => o.label) ?? null;
  assert.equal(values('#map(groups: ((legend: "A", color: ').length, 10);
  assert.equal(values('#map(groups: ((legend: "A", colour: ').length, 10);
  assert.ok(values('#map(routes: ((legend: "A", colour: "sk').includes('"sky blue"'));
  assert.deepEqual(values('#map(lines: ((name: "W", through: ((1, 2), (3, 4)), style: ').slice(0, 2), ['"wall"', '"road"']);
  assert.deepEqual(values('#map(points: ((at: "Rouen", icon: ', { icon: ["airport", "harbor"] }), ['"airport"', '"harbor"']);
  assert.deepEqual(values("#map(north: "), ["true", "false"]);
  assert.deepEqual(values("#map(icon-set: "), ["auto", "none"]);
  assert.deepEqual(values("#map(labels: "), ["auto", "true", "false", '"numbers"']);
  // (a key of its own not among them: none)
  assert.equal(values('#map(groups: ((legend: '), null);
});

test("helpAt and completeAt: a parameter whose name has a hyphen (icon-set)", () => {
  assert.equal(helpAt("#map(icon-set: none)", 8, params).row.names[0], "icon-set");
  assert.ok(completeAt("#map(icon", 9, params).options.some(o => o.label === "icon-set"));
});

test("where: an array's .map(…) is not the atlas's map", () => {
  const text = "#let xs = (1, 2).map(x => x, ";
  assert.equal(where(text, text.length), null);
  assert.equal(completeAt(text, text.length, params, true), null);
  assert.equal(helpAt("#let xs = (1,).map(pole: 1)", 21, params), null);
});

test("completeAt: projection's, elevation's and lenient's values", () => {
  const values = text => completeAt(text, text.length, params)?.options.map(o => o.label) ?? null;
  assert.deepEqual(values("#map(projection: "), ["auto", '"equirectangular"', '"albers"', '"lambert"', '"equal-earth"']);
  assert.deepEqual(values("#map(elevation: "), ["true", "false"]);
  assert.deepEqual(values("#map(lenient: "), ["true", "false"]);
});

test("completeAt: a parameter's values known once the atlas is read (year's layers, zoom's places), after VALUES'", () => {
  const more = { year: [{ label: "1914", detail: "1914–1918" }], zoom: ['"Paris"'] };
  const options = text => completeAt(text, text.length, params, false, {}, more)?.options ?? null;
  assert.deepEqual(options("#map(year: ").map(o => [o.label, o.apply, o.detail]), [["1914", "1914", "1914–1918"]]);
  assert.deepEqual(options("#map(zoom: ").map(o => o.label), ["auto", "false", '"Paris"']);
  // (none known: none offered)
  assert.equal(completeAt("#map(year: ", 11, params), null);
});
