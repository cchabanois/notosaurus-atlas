// The editor's completion of places (demo.js): the countries, cities, regions, rivers, reliefs
// and waters the atlas has, read from its own archive (the one the page mounts for Typst), those
// a parameter takes offered, the map's own first: a city among the countries on the map, by
// population; a river, relief or water touching them. Typed in any of the atlas's six
// languages, written in the map's. Pure functions but `untar`: places.test.mjs.
import { decode } from "cborg";

// The atlas's languages, in the order of a place's names ("ln": an index in its "n", -1 none)
const LANGUAGES = ["fr", "en", "de", "es", "it", "pt"];
// How many places are offered when the map gives nothing to choose them by (no country yet)
const WORLD = 30;

// A name as the atlas compares names: lower case, no accents, - ' ’ . as spaces
export const fold = name => name.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase()
  .replace(/[-'’.]/g, " ").replace(/\s+/g, " ").trim();

// A place's name in a language: that language's, else English's, else the first of the others
// (as the atlas writes it, its name-in)
export function nameIn(item, lang) {
  if (!item.ln) return item.n[0];
  for (const l of [lang, "en", ...LANGUAGES]) {
    const j = LANGUAGES.indexOf(l);
    if (j >= 0 && item.ln[j] >= 0) return item.n[item.ln[j]];
  }
  return item.n[0];
}

// The files of a .tar.gz, by path (the atlas's archive: flat, ustar)
export async function untar(gzipped) {
  const stream = new Blob([gzipped]).stream().pipeThrough(new DecompressionStream("gzip"));
  const tar = new Uint8Array(await new Response(stream).arrayBuffer());
  const files = new Map();
  const text = (from, length) => new TextDecoder().decode(tar.subarray(from, from + length)).replace(/\0.*$/s, "");
  for (let at = 0; at + 512 <= tar.length;) {
    const name = text(at, 100);
    if (!name) break;
    const size = parseInt(text(at + 124, 12).trim() || "0", 8);
    const prefix = text(at + 345, 155);
    files.set(prefix ? prefix + "/" + name : name, tar.subarray(at + 512, at + 512 + size));
    at += 512 + Math.ceil(size / 512) * 512;
  }
  return files;
}

// The atlas's places, from its files (a map of path to bytes, CBOR as the atlas ships them, or
// to their values): the countries (by code), cities, parts of the world, rivers, reliefs,
// waters, capes and canals; a country's regions read when asked (regions/<code>.cbor)
export function indexOf(files) {
  const read = path => {
    const found = files.get(path);
    if (found === undefined) return null;
    return found instanceof Uint8Array ? decode(found) : found;
  };
  const atlas = read("atlas.cbor"), ways = read("ways.cbor");
  const regions = new Map();
  return {
    countries: atlas.countries,
    cities: atlas.cities,
    areas: atlas.areas || [],
    rivers: read("rivers.cbor"),
    reliefs: read("reliefs.cbor"),
    waters: read("waters.cbor"),
    capes: ways.capes,
    canals: ways.canals,
    regions(code) {
      if (!regions.has(code)) {
        const found = read(`regions/${code}.cbor`);
        regions.set(code, found ? [...found.groups, ...found.units] : []);
      }
      return regions.get(code);
    },
  };
}

// A country's code from a name or code as the map says it (its keys: its names, ISO codes)
const countryOf = (index, name) => {
  const key = fold(name);
  for (const [code, c] of Object.entries(index.countries)) if (c.k.includes(key)) return code;
  return null;
};
// The two-letter code a city's country goes by after a comma ("Valencia, ES")
const shortCode = (index, code) => {
  const two = (index.countries[code]?.k || []).find(k => /^[a-z]{2}$/.test(k));
  return two ? two.toUpperCase() : code;
};

// The map's language: its lang, else the page's (#set text(lang: …)), else English
export function languageOf(text) {
  const said = /\blang\s*:\s*"([a-z]{2})"/.exec(text);
  return said && LANGUAGES.includes(said[1]) ? said[1] : "en";
}

// The countries on the map as written so far: its countries, its groups' and zones', its
// frame's (a part of the world: its countries), by code. `where`: help.js's
export function shownCountries(text, index, where) {
  const shown = new Set();
  for (const m of text.matchAll(/"((?:[^"\\]|\\.)*)"/g)) {
    const at = where(text, m.index + 1);
    if (!at || !(at.holder === "countries" || (at.param === "countries" && !at.holder) || at.param === "frame")) continue;
    const code = countryOf(index, m[1]);
    if (code) { shown.add(code); continue; }
    const area = index.areas.find(a => a.k.includes(fold(m[1])));
    if (area) area.c.forEach(c => shown.add(c));
  }
  return [...shown];
}

// What a parameter (or a key of one) takes: the kinds of places offered there, in their order
export function kindsAt(at) {
  const { param, holder: key } = at;
  if (key === "countries" || (param === "countries" && !key)) return ["countries", "areas"];
  if (key === "regions" || (param === "regions" && !key)) return ["regions"];
  if (param === "cities" || (param === "circles" && key === "values")) return ["cities"];
  if (param === "rivers" || param === "reliefs" || param === "waters") return [param];
  if (param === "routes" && key === "places") return ["cities", "capes", "canals", "seas", "countries"];
  if (param === "flows" && (key === "from" || key === "to" || key === "places")) return ["cities", "countries", "areas"];
  if (param === "zones" && (key === "places" || key === "around")) return ["cities", "reliefs", "waters", "rivers"];
  if (param === "points" && key === "at") return ["cities"];
  if (param === "frame") return ["areas", "countries", "seas"];
  return [];
}

// Boxes overlap: [x0, y0, x1, y1]
const touches = (a, b) => a[0] <= b[2] && b[0] <= a[2] && a[1] <= b[3] && b[1] <= a[3];
const size = b => (b[2] - b[0]) * (b[3] - b[1]);

// The places of a kind for a map showing `shown`, the likeliest first: { item, detail?, code? }
// (with nothing typed and no country on the map, the WORLD likeliest only)
function placesOf(kind, index, shown, lang, typed) {
  const boxes = shown.map(c => index.countries[c]?.f || index.countries[c]?.b).filter(Boolean);
  const near = list => (boxes.length ? list.filter(e => boxes.some(b => touches(e.b, b))) : list);
  const top = list => (boxes.length || typed ? list : list.slice(0, WORLD));
  switch (kind) {
    case "countries":
      return Object.entries(index.countries).map(([code, item]) => ({ item, detail: shortCode(index, code) }))
        .sort((a, b) => nameIn(a.item, lang).localeCompare(nameIn(b.item, lang), lang));
    case "areas":
      return index.areas.map(item => ({ item, detail: "part of the world" }));
    case "cities": {
      const theirs = shown.length ? index.cities.filter(c => shown.includes(c.c)) : index.cities;
      // (on a map of countries, their capitals first)
      const capital = c => (shown.length && c.cap ? 1 : 0);
      const sorted = [...theirs].sort((a, b) => capital(b) - capital(a) || (b.p || 0) - (a.p || 0));
      return top(sorted).map(item => ({ item, code: item.c, detail: `${shortCode(index, item.c)}${item.p ? " · " + people(item.p) : ""}` }));
    }
    case "regions":
      return shown.flatMap(code => index.regions(code).map(item => ({ item, detail: shortCode(index, code) })))
        .sort((a, b) => nameIn(a.item, lang).localeCompare(nameIn(b.item, lang), lang));
    case "rivers":
      return top(near(index.rivers).sort((a, b) => b.len - a.len)).map(item => ({ item, detail: "river" }));
    case "reliefs":
      return top(near(index.reliefs).sort((a, b) => size(b.b) - size(a.b))).map(item => ({ item, detail: item.c }));
    case "waters":
    case "seas": {
      const waters = index.waters.filter(w => kind === "waters" || !w.lake);
      return top(near(waters).sort((a, b) => size(b.b) - size(a.b))).map(item => ({ item, detail: item.lake ? "lake" : "sea" }));
    }
    case "capes":
      return index.capes.map(item => ({ item, detail: "cape" }));
    case "canals":
      return index.canals.map(item => ({ item, detail: "canal" }));
  }
  return [];
}
const people = p => (p >= 1e6 ? (p / 1e6).toFixed(1).replace(/\.0$/, "") + " M" : Math.round(p / 1e3) + " k");

// The places to complete at `pos`, in a string a parameter of map takes places in: { from, to,
// options: [{ label, apply, detail, type }] } (filtered here: a name typed in any of the six
// languages finds the place, its name in the map's language written), or none
export function placesAt(text, pos, at, index, where) {
  let kinds = kindsAt(at);
  if (!kinds.length || !at.string) return null;
  let from = pos;
  while (from > 0 && text[from - 1] !== '"') from--;
  const typed = fold(text.slice(from, pos));
  const lang = languageOf(text);
  const shown = shownCountries(text, index, where);
  // (no country on the map: the world's cities after the rest, not thousands before a canal)
  if (!shown.length && kinds.length > 1) kinds = [...kinds.filter(k => k !== "cities"), ...kinds.filter(k => k === "cities")];
  const seen = new Set();
  const found = [];
  for (const kind of kinds) {
    for (const { item, detail, code } of placesOf(kind, index, shown, lang, typed)) {
      if (seen.has(item)) continue;
      seen.add(item);
      const keys = item.k || item.n.map(fold);
      const hit = !typed || keys.some(k => k.startsWith(typed) || k.includes(" " + typed));
      if (!hit) continue;
      // (a place without a name in each language, a canal: the name typed, else its first)
      const label = (!item.ln && typed && item.n.find(n => fold(n).startsWith(typed))) || nameIn(item, lang);
      // (a name typed in another language: that name beside it)
      const other = typed && !fold(label).startsWith(typed) && item.n.find(n => fold(n).startsWith(typed));
      found.push({ label, code, detail: other ? `${other} · ${detail}` : detail, type: kind === "cities" ? "variable" : "type" });
    }
  }
  // Two cities of a name on the map: each with its country after a comma
  const names = new Map();
  for (const o of found) if (o.code) names.set(o.label, (names.get(o.label) || 0) + 1);
  for (const o of found) o.apply = o.code && names.get(o.label) > 1 ? `${o.label}, ${shortCode(index, o.code)}` : o.label;
  // What would be written twice, once (a region and its group of one name; two cities of a
  // name in one country: the atlas takes the likeliest, the first)
  const written = new Set();
  const once = found.filter(o => !written.has(o.apply) && written.add(o.apply));
  // The names starting as typed first, in their order (then those found by another name or word)
  const first = o => fold(o.label).startsWith(typed);
  return { from, to: pos, options: [...once.filter(first), ...once.filter(o => !first(o))] };
}
