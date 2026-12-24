// The editor's completion of places (places.js): node --test tools/demo/places.test.mjs
// (tests/test_docs.py runs it, and checks it against the atlas's own archive)
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { gzipSync } from "node:zlib";
import { fold, nameIn, untar, indexOf, languageOf, shownCountries, kindsAt, placesAt, markedPlaces, yearsOf } from "./places.js";
import { where } from "./help.js";
import { encode } from "cborg";

const country = (n, ln, k, b) => ({ n, ln, k, b, f: b });
const files = new Map(Object.entries({
  "atlas.cbor": {
    countries: {
      FRA: country(["France", "Frankreich", "Francia", "França"], [0, 0, 1, 2, 2, 3], ["fr", "fra", "france", "frankreich", "francia", "franca"], [0, 0, 10, 10]),
      ESP: country(["Espagne", "Spain", "Spanien", "España", "Spagna", "Espanha"], [0, 1, 2, 3, 4, 5], ["es", "esp", "espagne", "spain", "spanien", "espana", "spagna", "espanha"], [-10, -10, 0, 0]),
      DEU: country(["Allemagne", "Germany", "Deutschland", "Alemania", "Germania", "Alemanha"], [0, 1, 2, 3, 4, 5], ["de", "deu", "allemagne", "germany", "deutschland", "alemania", "germania", "alemanha"], [10, 10, 20, 20]),
      VEN: country(["Venezuela"], [0, 0, 0, 0, 0, 0], ["ve", "ven", "venezuela"], [-50, 0, -40, 10]),
    },
    cities: [
      { c: "FRA", n: ["Lyon"], ln: [0, 0, 0, 0, 0, 0], k: ["lyon"], p: 1700000, cap: false },
      { c: "FRA", n: ["Paris"], ln: [0, 0, 0, 0, 0, 0], k: ["paris"], p: 11000000, cap: true },
      { c: "FRA", n: ["Marseille", "Marseilles"], ln: [0, 0, 0, 0, 0, 0], k: ["marseille", "marseilles"], p: 1600000, cap: false },
      { c: "ESP", n: ["Madrid"], ln: [0, 0, 0, 0, 0, 0], k: ["madrid"], p: 6000000, cap: true },
      { c: "ESP", n: ["Valencia", "Valence"], ln: [1, 0, 0, 0, 0, 0], k: ["valencia", "valence"], p: 800000, cap: false },
      { c: "VEN", n: ["Valencia"], ln: [0, 0, 0, 0, 0, 0], k: ["valencia"], p: 1500000, cap: false },
      { c: "FRA", n: ["Paris"], ln: [0, 0, 0, 0, 0, 0], k: ["paris"], p: 20000, cap: false },
      { c: "DEU", n: ["Berlin"], ln: [0, 0, 0, 0, 0, 0], k: ["berlin"], p: 3500000, cap: true, x: 15, y: 15 },
    ],
    areas: [{ n: ["Europe"], ln: [0, 0, 0, 0, 0, 0], k: ["europe"], c: ["FRA", "ESP", "DEU"] }],
  },
  "ways.cbor": { capes: [{ n: ["cap Horn", "Cape Horn"], ln: [0, 1, 1, 1, 1, 1], k: ["cap horn", "cape horn"] }], canals: [{ n: ["canal de Suez", "Suez Canal"], k: ["canal de suez", "suez canal"] }] },
  "rivers.cbor": [
    { n: ["Loire"], ln: [0, 0, 0, 0, 0, 0], k: ["loire"], b: [1, 1, 5, 5], len: 1000 },
    { n: ["Seine"], ln: [0, 0, 0, 0, 0, 0], k: ["seine"], b: [2, 2, 4, 4], len: 700 },
    { n: ["Orinoco"], ln: [0, 0, 0, 0, 0, 0], k: ["orinoco"], b: [-49, 1, -41, 9], len: 2000 },
  ],
  "reliefs.cbor": [{ n: ["Alpes", "Alps"], ln: [0, 1, 1, 1, 1, 1], k: ["alpes", "alps"], b: [8, 8, 12, 12], c: "mountain" }],
  "waters.cbor": [
    { n: ["Méditerranée", "Mediterranean Sea"], ln: [0, 1, 1, 1, 1, 1], k: ["mediterranee", "mediterranean sea"], b: [-5, -5, 15, 5], lake: false },
    { n: ["lac Léman", "Lake Geneva"], ln: [0, 1, 1, 1, 1, 1], k: ["lac leman", "lake geneva"], b: [12, 12, 13, 13], lake: true },
  ],
  "regions/FRA.cbor": { groups: [{ n: ["Bretagne"], k: ["bretagne"] }, { n: ["Finistère"], k: ["finistere"] }], units: [{ n: ["Finistère"], ln: [0, 0, 0, 0, 0, 0], k: ["finistere"] }] },
}));
// notosaurus-atlas-history's: its layers' years, 1914's states (a land of none, nameless)
const state = (n, k, b) => ({ n, ln: [0, 1, 1, 1, 1, 1], k, b, f: b });
const past = new Map(Object.entries({
  "history.cbor": { years: [[1914, 1914, 1918]], states: {} },
  "borders/1914.cbor": {
    countries: {
      "1914-0": state(["Empire allemand", "German Empire"], ["empire allemand", "german empire"], [10, 10, 20, 20]),
      "1914-1": state(["Autriche-Hongrie", "Austria-Hungary"], ["autriche hongrie", "austria hungary"], [20, 0, 30, 10]),
      "1914-2": { n: [], k: [], b: [0, 0, 1, 1], f: [0, 0, 1, 1] },
    },
  },
}));
const index = indexOf(new Map([...files, ["icons.json", { icons: { harbor: "M0", airport: "M1" } }]]), past);
// Completing at the end of `before` (the editor's closing quote and the rest after it)
const complete = (before, after = '"))') => {
  const text = before + after;
  return placesAt(text, before.length, where(text, before.length), index, where);
};
const labels = found => found.options.map(o => o.label);

test("fold and nameIn: as the atlas compares and writes names", () => {
  assert.equal(fold("Saint-Étienne’s"), "saint etienne s");
  const spain = index.countries.ESP;
  assert.deepEqual([nameIn(spain, "fr"), nameIn(spain, "de"), nameIn(index.canals[0], "en")], ["Espagne", "Spanien", "canal de Suez"]);
});

test("indexOf: the atlas's files as it ships them, CBOR", () => {
  const shipped = new Map([...files].map(([path, value]) => [path, encode(value)]));
  const read = indexOf(shipped);
  assert.deepEqual(read.countries, index.countries);
  assert.deepEqual([read.cities, read.rivers, read.canals], [index.cities, index.rivers, index.canals]);
  assert.deepEqual(read.regions("FRA"), index.regions("FRA"));
});

test("untar: the files of a .tar.gz", async () => {
  const header = (name, size) => {
    const h = new Uint8Array(512);
    h.set(new TextEncoder().encode(name));
    h.set(new TextEncoder().encode(size.toString(8).padStart(11, "0") + "\0"), 124);
    return h;
  };
  const body = new TextEncoder().encode('{"a":1}');
  const tar = new Uint8Array(512 * 4);
  tar.set(header("atlas.json", body.length), 0);
  tar.set(body, 512);
  const found = await untar(gzipSync(tar));
  assert.deepEqual([...found.keys()], ["atlas.json"]);
  assert.equal(new TextDecoder().decode(found.get("atlas.json")), '{"a":1}');
});

test("the map's language and countries as written so far", () => {
  assert.equal(languageOf('#set text(lang: "de")\n#map()'), "de");
  assert.equal(languageOf("#map()"), "en");
  const text = '#map(countries: ("Espagne",), groups: ((name: "G", countries: ("DEU",)),), cities: ("France",), frame: "Europe")';
  assert.deepEqual(shownCountries(text, index, where).sort(), ["DEU", "ESP", "FRA"]);
  assert.deepEqual(shownCountries('#map(countries: ("Spain",))', index, where), ["ESP"]);
  assert.deepEqual(shownCountries('#map(groups: ((name: "France", countries: ("Spain",)),))', index, where), ["ESP"]);
});

test("kindsAt: what a parameter or a key takes", () => {
  assert.deepEqual(kindsAt({ param: "cities", holder: null }), ["cities"]);
  assert.deepEqual(kindsAt({ param: "groups", holder: "countries" }), ["countries", "areas"]);
  assert.deepEqual(kindsAt({ param: "routes", holder: "places" }).slice(0, 2), ["cities", "capes"]);
  assert.deepEqual(kindsAt({ param: "routes", holder: "name" }), []);
  assert.deepEqual(kindsAt({ param: "lines", holder: "through" }), ["cities"]);
  assert.deepEqual(kindsAt({ param: "lines", holder: "between" }), ["countries", "regions"]);
});

test("cities: the map's countries', their capitals first, then by population", () => {
  assert.deepEqual(labels(complete('#map(countries: ("France",), cities: ("')), ["Paris", "Lyon", "Marseille"]);
  // (no country yet: the world's largest)
  assert.equal(labels(complete('#map(cities: ("'))[0], "Paris");
  // (typed in another language: found, its name in the map's)
  const found = complete('#map(countries: ("France",), cities: ("marseilles');
  assert.deepEqual(labels(found), ["Marseille"]);
});

test("homonyms on the map: each with its country after a comma", () => {
  const found = complete('#map(countries: ("Spain", "Venezuela"), cities: ("vale');
  assert.deepEqual(found.options.map(o => o.apply).sort(), ["Valencia, ES", "Valencia, VE"]);
  assert.deepEqual(complete('#map(countries: ("Spain",), cities: ("vale').options.map(o => o.apply), ["Valencia"]);
});

test("countries in any language, written in the map's; with its frame's", () => {
  const found = complete('#map(countries: ("allem');
  assert.deepEqual(labels(found), ["Germany"]);
  assert.match(found.options[0].detail, /Allemagne/);
  assert.deepEqual(labels(complete('#map(lang: "fr", countries: ("allem')), ["Allemagne"]);
  assert.ok(labels(complete('#map(countries: ("')).includes("Europe"));
});

test("regions, rivers, reliefs, waters: of the map's countries", () => {
  assert.deepEqual(labels(complete('#map(countries: ("France",), regions: ("')), ["Bretagne", "Finistère"]);
  assert.deepEqual(labels(complete('#map(countries: ("France",), rivers: ("')), ["Loire", "Seine"]);
  assert.deepEqual(labels(complete('#map(countries: ("Venezuela",), rivers: ("')), ["Orinoco"]);
  assert.deepEqual(labels(complete('#map(countries: ("France",), waters: ("')), ["Mediterranean Sea"]);
  assert.deepEqual(labels(complete('#map(countries: ("Germany",), waters: ("')), ["Lake Geneva"]);
});

test("a route's places: cities, capes, canals, seas", () => {
  const found = labels(complete('#map(countries: ("France",), routes: ((legend: "R", places: ("'));
  assert.deepEqual(found.slice(0, 5), ["Paris", "Lyon", "Marseille", "Cape Horn", "canal de Suez"]);
  assert.ok(!found.includes("Lake Geneva"));
  // (no country: the capes, canals and seas before the world's cities)
  assert.deepEqual(labels(complete('#map(routes: ((legend: "R", places: ("')).slice(0, 2), ["Cape Horn", "canal de Suez"]);
  // (the names starting as typed first; a canal by the name typed)
  assert.deepEqual(labels(complete('#map(routes: ((legend: "R", places: ("su')), ["Suez Canal"]);
  assert.deepEqual(labels(complete('#map(routes: ((legend: "R", places: ("ca')).slice(0, 2), ["Cape Horn", "canal de Suez"]);
  assert.equal(complete('#map(routes: ((legend: "'), null);
  assert.equal(complete("#map(countries: (", ""), null);
});

test("a map of a past year: that year's states, never today's countries, regions nor parts of the world", () => {
  const found = complete('#map(year: 1914, countries: ("aus');
  assert.deepEqual(labels(found), ["Austria-Hungary"]);
  assert.match(found.options[0].detail, /1914/);
  const all = labels(complete('#map(year: 1914, countries: ("'));
  assert.deepEqual(all, ["Austria-Hungary", "German Empire"]);  // (nameless land, Europe, France: none)
  assert.deepEqual(labels(complete('#map(year: 1914, groups: ((legend: "E", empire: "ger', '"),))')), ["German Empire"]);
  // (a state's towns: today's where it lay)
  assert.deepEqual(labels(complete('#map(year: 1914, countries: ("German Empire",), cities: ("')), ["Berlin"]);
  assert.deepEqual(labels(complete('#map(year: 1914, countries: ("German Empire",), regions: ("')), []);
  // (a year of today's, or out of the layers: today's countries)
  assert.deepEqual(labels(complete('#map(year: 2000, countries: ("aus')), []);
  assert.ok(labels(complete('#map(year: 2000, countries: ("')).includes("France"));
});

test("a past map's frame: a part of the world too (its countries' alone today's), its states", () => {
  assert.deepEqual(labels(complete('#map(year: 1914, frame: "Eur', '")')), ["Europe"]);
  assert.deepEqual(labels(complete('#map(year: 1914, frame: "aus', '")')), ["Austria-Hungary"]);
  assert.deepEqual(labels(complete('#map(year: 1914, countries: ("Eur')), []);
});

test("a past map's point: at a town, never at a state (the map refuses one), nor marked for a zoom", () => {
  assert.deepEqual(kindsAt({ param: "points", holder: "at" }, true), ["cities"]);
  assert.deepEqual(labels(complete('#map(year: 1914, points: ((at: "aus', '"),))')), []);
  assert.deepEqual(labels(complete('#map(year: 1914, points: ((at: "Ber', '"),))')), ["Berlin"]);
  assert.deepEqual(markedPlaces('#map(year: 1914, points: ((at: "Austria-Hungary"), (at: "Berlin")), zoom: ', index, where), ["Berlin"]);
});

test("shades' values: countries and regions; a frame: a region of the map's countries too", () => {
  assert.deepEqual(labels(complete('#map(countries: ("France",), shades: (values: ("fr', '": 1)))')), ["France"]);
  assert.ok(labels(complete('#map(countries: ("France",), shades: (values: ("', '": 1)))')).includes("Bretagne"));
  assert.deepEqual(kindsAt({ param: "frame", holder: null }), ["parts", "countries", "regions", "seas"]);
  assert.ok(labels(complete('#map(countries: ("France",), frame: "', '")')).includes("Bretagne"));
});

test("the points' icons: the atlas's", () => {
  assert.deepEqual(index.icons, ["airport", "harbor"]);
  assert.deepEqual(indexOf(files).icons, []);
});

// The atlas's own archive (ATLAS_ARCHIVE: tests/test_docs.py gives it): read whole, quickly,
// its places offered as a map of France, of Spain and Venezuela, of Egypt asks
test("the atlas's own archive", { skip: !process.env.ATLAS_ARCHIVE && "no ATLAS_ARCHIVE" }, async () => {
  const history = process.env.ATLAS_HISTORY_ARCHIVE ? await untar(readFileSync(process.env.ATLAS_HISTORY_ARCHIVE)) : new Map();
  const atlas = indexOf(await untar(readFileSync(process.env.ATLAS_ARCHIVE)), history);
  const run = before => {
    const text = before + '"))';
    return placesAt(text, before.length, where(text, before.length), atlas, where);
  };
  assert.ok(Object.keys(atlas.countries).length > 200 && atlas.cities.length > 4000);
  assert.deepEqual(labels(run('#map(countries: ("France",), cities: ("')).slice(0, 2), ["Paris", "Lyon"]);
  assert.deepEqual(labels(run('#map(countries: ("allem')), ["Germany"]);
  assert.deepEqual(run('#map(countries: ("Spain", "Venezuela"), cities: ("Valencia').options.map(o => o.apply).sort(), ["Valencia, ES", "Valencia, VE"]);
  assert.ok(labels(run('#map(countries: ("France",), regions: ("')).includes("Brittany"));
  assert.equal(labels(run('#map(countries: ("Egypt",), rivers: ("'))[0], "Nile");
  assert.equal(labels(run('#map(routes: ((legend: "R", places: ("suez'))[0], "Suez Canal");
  assert.ok(atlas.icons.includes("harbor") && atlas.icons.length >= 40);
  assert.deepEqual(labels(run('#map(points: ((at: "allem')), ["Germany"]);
  assert.deepEqual(markedPlaces('#map(cities: "Chamonix", reliefs: ("Alpes", "mont Blanc", "Etna"), points: ((at: "France", icon: "harbor"),))', atlas, where), ["Chamonix", "mont Blanc", "Etna"]);
  if (process.env.ATLAS_HISTORY_ARCHIVE) {
    assert.deepEqual(yearsOf(atlas).slice(0, 2), [{ label: "1815", detail: "1815–1858" }, { label: "1866", detail: "1859–1870" }]);
    assert.ok(yearsOf(atlas).some(y => y.label === "1938" && y.detail === "1938"));
    assert.ok(labels(run('#map(year: 1914, countries: ("austria')).some(l => /^Austria.Hungary$/.test(l)));
    assert.ok(labels(run('#map(year: 1914, countries: ("German Empire",), cities: ("')).includes("Berlin"));
    // (a past map's frame: a continent, a part of the world; a point never at a state of then)
    assert.ok(["Europe", "Western Europe"].every(l => labels(run('#map(year: 1914, frame: "Eur')).includes(l)));
    assert.ok(!labels(run('#map(year: 1914, points: ((at: "Aus')).some(l => /Hungary/.test(l)));
  }
});

test("a point at a city or a country", () => {
  assert.deepEqual(kindsAt({ param: "points", holder: "at" }), ["cities", "countries"]);
  assert.deepEqual(labels(complete('#map(points: ((at: "allem', '", icon: "harbor"),))')), ["Germany"]);
  assert.deepEqual(labels(complete('#map(countries: ("France",), points: ((at: "Ly', '"),))')), ["Lyon"]);
});

test("a zoom: the places the map marks (its cities, its points at a town or named, its peaks), as written; its own map's alone", () => {
  const atlas = indexOf(new Map([...files, ["reliefs.cbor", [
    { n: ["Alpes", "Alps"], ln: [0, 1, 1, 1, 1, 1], k: ["alpes", "alps"], b: [8, 8, 12, 12], c: "mountain" },
    { n: ["mont Blanc", "Mont Blanc"], ln: [0, 1, 1, 1, 1, 1], k: ["mont blanc"], b: [9, 9, 9, 9], c: "peak" },
  ]]]));
  const map = '#map(cities: ("Paris", (name: "Lyon", label: false)), points: ((at: "Marseille", icon: "harbor"), (at: "Spain", icon: "harbor"), (at: (1, 2), name: "Camp")), reliefs: ("Alpes", "mont Blanc"), zoom: ';
  // (a point by its coordinates, its name: the map takes zoom: "Camp", as its refusal lists it)
  assert.deepEqual(markedPlaces(map, atlas, where), ["Paris", "Lyon", "Marseille", "Camp", "mont Blanc"]);
  assert.deepEqual(kindsAt({ param: "zoom", holder: null }), ["marked"]);
  const run = (before, after) => { const text = before + after; return labels(placesAt(text, before.length, where(text, before.length), atlas, where)); };
  assert.deepEqual(run(map + '("Paris", "', '"))'), ["Paris", "Lyon", "Marseille", "Camp", "mont Blanc"]);
  // (another map's places: none of this one's)
  const two = '#map(cities: ("Lyon",))\n#map(cities: ("Paris",), zoom: ';
  assert.deepEqual(markedPlaces(two, atlas, where, two.length), ["Paris"]);
  assert.deepEqual(run(two + '"', '")'), ["Paris"]);
  assert.deepEqual(run(map + '"mar', '")'), ["Marseille"]);
});

test("year's values: the history's layers, the years each stands for", () => {
  assert.deepEqual(yearsOf(index), [{ label: "1914", detail: "1914–1918" }]);
  assert.deepEqual(yearsOf(indexOf(files)), []);
});
