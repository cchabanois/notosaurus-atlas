// The editor's help on map's parameters (demo.js): what the code around a position is (in
// map(…), which parameter, which key of it), the help a name shows, the completions offered.
// Its text is the README's table of parameters (params.json, by tools/docs.py site); nothing
// here but how to read the code. Pure functions: help.test.mjs.

// The values a parameter takes, when they are few (the README's table says them)
export const VALUES = {
  pole: ['"north"', '"south"'],
  labels: ["auto", "true", "false", '"numbers"'],
  insets: ["true", "false"],
  projection: ["auto", '"equirectangular"', '"albers"', '"lambert"', '"equal-earth"'],
  zoom: ["auto", "false"],
  locator: ["true", "false"],
  scale: ["true", "false"],
  north: ["true", "false"],
  parallels: ["true", "false"],
  grid: ["true", "false", "10"],
  elevation: ["true", "false"],
  print: ['"color"', '"bw"'],
  "icon-set": ["auto", "none"],
  lang: ["auto", "none", '"en"', '"fr"', '"de"', '"es"', '"it"', '"pt"'],
  lenient: ["true", "false"],
};
// (tests/test_docs.py checks every value the README's table lists is here)
// The values a key of a parameter's dictionaries takes, when they are few, wherever it is: a
// route's way, a group's, zone's, route's or flow's color (read.typ's colour-names), a
// line's style (its line-styles); a point's icon: the atlas's (completeAt's `extra`)
const COLORS = ["orange", "blue", "green", "pink", "red", "yellow", "sky blue", "brown", "purple", "gray"].map(c => `"${c}"`);
export const KEY_VALUES = {
  by: ['"sea"', '"land"'],
  color: COLORS,
  // (the atlas's British spelling, taken too)
  colour: COLORS,
  style: ["wall", "road", "rail", "front", "border", "line"].map(s => `"${s}"`),
};

// Where `pos` is in `text`: none outside map(…); else its depth (0: among map's own
// arguments), the parameter it is in (`param`), the key it is under at its own depth (`key`),
// the nearest key holding it under the parameter (`holder`), whether in a string, where its
// map( starts (`map`: one map's own among a document's several)
export function where(text, pos) {
  const before = text.slice(0, pos);
  // (from the last map( back to the first: one at 0 the last tried, lastIndexOf's from -1
  // finding it again)
  for (let start = before.lastIndexOf("map("); start >= 0; start = start > 0 ? before.lastIndexOf("map(", start - 1) : -1) {
    // (never another name's end, nor a method's: an array's .map(…))
    if ((start > 0 && /[\w.-]/.test(before[start - 1])) || commented(text, start)) continue;
    const found = scan(before, start + 4);
    if (found) return { ...found, map: start };
  }
  return null;
}

// Whether `i` is in a line's comment (after a // outside a string)
function commented(text, i) {
  let quote = false;
  for (let j = text.lastIndexOf("\n", i - 1) + 1; j < i; j++) {
    if (quote) { if (text[j] === "\\") j++; else if (text[j] === '"') quote = false; }
    else if (text[j] === '"') quote = true;
    else if (text[j] === "/" && text[j + 1] === "/") return true;
  }
  return false;
}

function scan(text, from) {
  const keys = [null];  // the last key at each depth
  let quote = false;
  for (let i = from; i < text.length; i++) {
    const c = text[i];
    if (quote) {
      if (c === "\\") i++;
      else if (c === '"') quote = false;
      continue;
    }
    if (c === '"') quote = true;
    else if (c === "/" && text[i + 1] === "/") {
      const end = text.indexOf("\n", i);
      if (end < 0) return { depth: keys.length - 1, param: keys[0], key: keys.at(-1), comment: true };
      i = end;
    } else if (c === "(" || c === "[") keys.push(null);
    else if (c === ")" || c === "]") {
      keys.pop();
      if (keys.length === 0) return null;  // map(…) closed before pos
    } else if (c === ",") keys[keys.length - 1] = null;
    else if (/[A-Za-z_]/.test(c) && !/[\w-]/.test(text[i - 1] || "")) {
      const word = /^[A-Za-z_][\w-]*/.exec(text.slice(i))[0];
      if (/^\s*:/.test(text.slice(i + word.length))) keys[keys.length - 1] = word;
      i += word.length - 1;
    }
  }
  // (holder: the nearest key holding pos, under the parameter: a list's, places: ("…", …))
  const holder = keys.slice(1).reverse().find(k => k) ?? null;
  return { depth: keys.length - 1, param: keys[0], key: keys.at(-1), holder, string: quote };
}

// The parameters taking one dictionary, not a list of them: their keys right inside it
// (circles: (values: …, unit: …)); the others' keys in each of their list's dictionaries
export const ONE = ["circles", "labels", "shades"];
// The keys whose value may be a dictionary of the form after the first (a flow's end:
// from: (places: (…), name: "…"))
export const ENDS = ["from", "to"];

// The README's row of a parameter, by any of its names
export const rowOf = (params, name) => params.find(p => p.names.includes(name)) || null;

// The keys a parameter's dictionaries hold: those its "takes" names in each of its forms, a
// dictionary `(name: …, places: …)` or a key and its value `value: "density"` (a GeoJSON's form
// after the first: points', zones', shades' shape and key), but a place's own `(name: "Po",
// label: false)` (labels'); `end`: a flow's end's, the forms after one holding a key of ENDS
// (from: …, to: …), its own then its first alone; its row's past keys (`past`: a group's empire,
// notosaurus-atlas-history's) when `past`
export function keysOf(row, end = false, past = false) {
  if (!row) return [];
  const forms = [...row.takes.matchAll(/`([^`]*)`/g)].map(m => m[1])
    .filter(code => /^\(.*\)$/s.test(code) || /^[a-z]+:/.test(code))
    .map(code => [...code.matchAll(/(?:^|[(,]\s*)([a-z]+):/g)].map(k => k[1]));
  const ends = forms.length > 0 && forms[0].some(k => ENDS.includes(k));
  const place = keys => keys.every(k => k === "name" || k === "label");
  const keys = ends ? (end ? forms.slice(1).flat() : forms[0])
    : end ? [] : [...(forms[0] || []), ...forms.slice(1).filter(k => !place(k)).flat()];
  return [...new Set([...keys, ...(past && !end ? Object.keys(row.past || {}) : [])])];
}

// Whether the map( `at` is in (where()'s) is of a past year: its own year (year: 1914) before
// 1992, notosaurus-atlas-history's states
export const TODAY_FROM = 1992;
export function pastMap(text, at) {
  for (const m of text.matchAll(/\byear\s*:\s*(\d{3,4})\b/g)) {
    const here = where(text, m.index);
    if (here && here.map === at.map && here.depth === 0 && !here.comment) return Number(m[1]) < TODAY_FROM;
  }
  return false;
}

// The keys offered where `at` is (where()'s): a dictionary's own, at the depth its parameter
// holds them (a past map's too: `past`); else none
export function keysAt(params, at, past = false) {
  const row = rowOf(params, at.param);
  if (at.depth === (ONE.includes(at.param) ? 1 : 2)) return keysOf(row, false, past);
  // (an end: the dictionary of a key of ENDS, in a list's dictionary)
  if (at.depth === 3 && ENDS.includes(at.holder)) return keysOf(row, true);
  return [];
}

// The help of the name at `pos` (a word followed by ":" or map itself): { row, name, of }
// (of: the parameter whose key it is), or none
export function helpAt(text, pos, params) {
  let from = pos, to = pos;
  while (from > 0 && /[\w-]/.test(text[from - 1])) from--;
  while (to < text.length && /[\w-]/.test(text[to])) to++;
  const name = text.slice(from, to);
  if (!/^[A-Za-z_]/.test(name)) return null;
  const after = text.slice(to);
  if (name === "map" && /^\s*\(/.test(after) && !/[\w.-]/.test(text[from - 1] || "")) return { from, to, name, map: true };
  if (!/^\s*:/.test(after)) return null;
  const at = where(text, from);
  if (!at || at.string || at.comment) return null;
  if (at.depth === 0) { const row = rowOf(params, name); return row ? { from, to, name, row } : null; }
  const row = rowOf(params, at.param);
  // (a key of the past's, empire: its own help, notosaurus-atlas-history's, on any map)
  const past = row?.past?.[name];
  if (past && keysAt(params, at, true).includes(name)) return { from, to, name, row: past, of: at.param };
  return row && keysAt(params, at).includes(name) ? { from, to, name, row, of: at.param } : null;
}

// What to complete at `pos`: { from, to?, options: [{ label, apply, detail?, row?, type }] },
// or none; `extra`: the values of keys known once the atlas is read ({ icon: […] }, its icons'
// names); `more`: a parameter's values known once the atlas is read and the map written, after
// VALUES' (year: its layers, zoom: the places the map marks), each a value or { label, detail }
export function completeAt(text, pos, params, explicit = false, extra = {}, more = {}) {
  const at = where(text, pos);
  if (!at || at.comment) return null;
  const before = text.slice(0, pos);
  // A key's value, when it takes few
  const value = /([A-Za-z_][\w-]*)\s*:\s*("?[\w -]*)$/.exec(before);
  const keyed = { ...KEY_VALUES, ...Object.fromEntries(Object.entries(extra).map(([k, v]) => [k, v.map(x => `"${x}"`)])) };
  // (labels' kinds take labels' values: labels: (reliefs: false))
  const own = value && at.depth === 0 && [...(VALUES[value[1]] || []), ...(more[value[1]] || [])];
  const few = value && (at.depth === 0 ? own.length && own : keyed[value[1]] || (at.param === "labels" && at.depth === 1 ? VALUES.labels : null));
  if (few) {
    // (the closing quote the editor has put after an opening one, replaced too)
    const to = value[2].startsWith('"') && text[pos] === '"' ? pos + 1 : pos;
    const option = v => (typeof v === "string" ? { label: v } : v);
    return { from: pos - value[2].length, to, options: few.map(option).map(({ label, detail }) => ({ label, apply: label, detail, type: "constant" })) };
  }
  if (at.string) return null;
  // A parameter's or a key's name, where an argument starts
  const word = /([A-Za-z_][\w-]*)?$/.exec(before)[0];
  const ahead = before.slice(0, pos - word.length).trimEnd();
  if (!/[(,]$/.test(ahead) || (!word && !explicit)) return null;
  if (at.depth === 0) {
    return { from: pos - word.length, options: params.flatMap(row => row.names.map(n => ({ label: n, apply: n + ": ", row, type: "property" }))) };
  }
  const row = rowOf(params, at.param);
  // (a past map's keys too: a group's empire)
  const keys = keysAt(params, at, pastMap(text, at));
  if (!keys.length) return null;
  return { from: pos - word.length, options: keys.map(k => ({ label: k, apply: k + ": ", row: row.past?.[k] || row, of: at.param, type: "property" })) };
}
