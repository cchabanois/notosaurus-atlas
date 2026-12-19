// The live demo's script (docs/demo.html): bundled by build.mjs with the packages it imports,
// served by the site with typst.ts's WebAssembly and the fonts (demo/): nothing fetched from a
// server of another's
import { $typst, TypstSnippet } from "@myriaddreamin/typst.ts/contrib/all-in-one-lite";
import { MemoryAccessModel } from "@myriaddreamin/typst.ts/dist/esm/fs/memory.mjs";
import { EditorView, basicSetup } from "codemirror";
import { EditorState, Compartment } from "@codemirror/state";
import { keymap, hoverTooltip } from "@codemirror/view";
import { helpAt, completeAt, where } from "./help.js";
import { dropUnsafeLinks } from "./links.js";
import { untar, indexOf, placesAt, markedPlaces, yearsOf } from "./places.js";
import { oneDark } from "@codemirror/theme-one-dark";
import { StreamLanguage, HighlightStyle, syntaxHighlighting } from "@codemirror/language";
import { tags as t } from "@lezer/highlight";

// Typst as these maps write it: #import, #set, #let, calls, named arguments, strings, numbers
// with units, comments, true/false/none/auto
const typst = StreamLanguage.define({
  name: "typst",
  startState: () => ({ comment: false }),
  token(stream, state) {
    if (state.comment) { if (stream.skipTo("*/")) { stream.next(); stream.next(); state.comment = false; } else stream.skipToEnd(); return "comment"; }
    if (stream.match("//")) { stream.skipToEnd(); return "comment"; }
    if (stream.match("/*")) { state.comment = true; return "comment"; }
    if (stream.match(/^"(?:[^"\\]|\\.)*"?/)) return "string";
    if (stream.match(/^#(?:import|include|set|show|let|if|else|for|in|while|return|context)\b/)) return "keyword";
    if (stream.match(/^(?:import|include|set|show|let|if|else|for|in|while|return|context|and|or|not)\b/)) return "keyword";
    if (stream.match(/^(?:true|false|none|auto)\b/)) return "atom";
    if (stream.match(/^-?\d+(?:\.\d+)?(?:cm|mm|in|pt|em|fr|deg|rad|%)?/)) return "number";
    if (stream.match(/^@preview\/[\w-]+:[\d.]+/)) return "string";
    if (stream.match(/^#?[A-Za-z_][\w-]*(?=\s*:)/)) return "propertyName";
    if (stream.match(/^#?[A-Za-z_][\w-]*(?=\()/)) return "variableName.function";
    if (stream.match(/^#?[A-Za-z_][\w-]*/)) return "variableName";
    stream.next();
    return null;
  },
  languageData: { commentTokens: { line: "//", block: { open: "/*", close: "*/" } } },
});
const typstHighlight = HighlightStyle.define([
  { tag: t.comment, color: "#7d8590", fontStyle: "italic" },
  { tag: t.keyword, color: "#b0306a" },
  { tag: t.string, color: "#2f7d4f" },
  { tag: t.number, color: "#a35c00" },
  { tag: t.atom, color: "#a35c00" },
  { tag: t.propertyName, color: "#0b6aa8" },
  { tag: t.function(t.variableName), color: "#6f42c1" },
]);

const GROUPS = await fetch("maps.json").then(r => r.json());
// map's parameters as the README's table says them (params.json): the editor's help
const PARAMS = await fetch("params.json").then(r => r.json());
// (the atlases' archives, named by the packages' version: on the page, its data-atlas and
// data-history; notosaurus-atlas-history imports notosaurus-atlas)
const ATLAS = document.body.dataset.atlas, HISTORY = document.body.dataset.history;
const FONTS = ["Regular", "Italic", "Bold", "BoldItalic"].map(s => `demo/fonts/LibertinusSerif-${s}.otf`);
const $ = id => document.getElementById(id);
const maps = new Map(GROUPS.flatMap(g => g.maps.map(m => [m.id, m])));

// The examples, by region
for (const g of GROUPS) {
  const group = document.createElement("optgroup");
  group.label = g.heading;
  for (const m of g.maps) group.append(new Option(m.title, m.id));
  $("maps").append(group);
}

// The source: an example, or one shared (#code=…)
const fromHash = () => {
  const p = new URLSearchParams(location.hash.slice(1));
  if (p.get("code")) {
    try { return { code: new TextDecoder().decode(Uint8Array.from(atob(p.get("code").replace(/-/g, "+").replace(/_/g, "/")), c => c.charCodeAt(0))) }; } catch { /* a broken link: the first example */ }
  }
  const m = maps.get(p.get("example")) || maps.get("france") || [...maps.values()][0];
  return { id: m.id, code: m.code };
};
let current = fromHash();
if (current.id) $("maps").value = current.id; else $("maps").selectedIndex = -1;
$("title").textContent = current.id ? maps.get(current.id).title : "Shared map";

// The editor, its theme the page's
const dark = window.matchMedia("(prefers-color-scheme: dark)");
const theme = new Compartment();
// The help: a parameter's (or one of its keys') on hovering it, map's own on map; completions
// of parameters, keys and the values few take (help.js), each with its help
const code = text => {
  // (the README's `code` as <code>, the rest as text)
  const p = document.createElement("span");
  text.split(/`([^`]*)`/).forEach((part, i) => p.append(i % 2 ? Object.assign(document.createElement("code"), { textContent: part }) : part));
  return p;
};
const helpOf = ({ row, name, of, map }) => {
  const box = document.createElement("div");
  box.className = "atlas-help";
  const head = box.appendChild(document.createElement("div"));
  head.className = "atlas-help-head";
  if (map) {
    head.append(code("`map(…)`"));
    box.append(Object.assign(document.createElement("p"), { textContent: PARAMS.intro }));
    box.append(code(PARAMS.rows.flatMap(r => r.names).map(n => "`" + n + "`").join(" ")));
    return box;
  }
  head.append(code(of ? `\`${name}\` of \`${of}\`` : row.names.map(n => "`" + n + "`").join(", ")));
  // (a parameter of notosaurus-atlas-history's map alone, year, or a key, a group's empire)
  if (row.package) head.append(" ", code(`of \`${row.package}\``));
  for (const [label, text] of [["Takes", row.takes], ["Draws", row.draws]]) {
    const p = box.appendChild(document.createElement("p"));
    p.append(Object.assign(document.createElement("b"), { textContent: label + " " }), code(text));
  }
  return box;
};
const hover = hoverTooltip((v, pos) => {
  const found = helpAt(v.state.doc.toString(), pos, PARAMS.rows);
  return found && { pos: found.from, end: found.to, above: true, create: () => ({ dom: helpOf(found) }) };
});
// (the atlas's places, once its archive is read: places.js)
let PLACES = null;
const complete = context => {
  const text = context.state.doc.toString();
  // (once the atlas is read: its icons, the history's layers, the places a zoom may name)
  const known = PLACES ? [{ icon: PLACES.icons }, { year: yearsOf(PLACES), zoom: markedPlaces(text, PLACES, where, context.pos).map(n => JSON.stringify(n)) }] : [];
  const found = completeAt(text, context.pos, PARAMS.rows, context.explicit, ...known);
  if (!found) {
    // A place, in a string a parameter takes places in: filtered there (a name in any language)
    const at = PLACES && where(text, context.pos);
    const places = at && placesAt(text, context.pos, at, PLACES, where);
    return places && places.options.length ? {
      from: places.from,
      to: places.to,
      filter: false,  // (and kept in their order)
      options: places.options.map(o => ({ label: o.label, apply: o.apply, detail: o.detail, type: o.type })),
    } : null;
  }
  return found && {
    from: found.from,
    to: found.to,
    validFor: /^"?[\w -]*$/,
    options: found.options.map(o => ({ label: o.label, apply: o.apply, detail: o.detail, type: o.type, info: o.row && (() => helpOf({ ...o, name: o.label })) })),
  };
};

const view = new EditorView({
  parent: $("editor"),
  state: EditorState.create({
    doc: current.code,
    extensions: [
      basicSetup, typst, typst.data.of({ autocomplete: complete }), hover, syntaxHighlighting(typstHighlight), theme.of(dark.matches ? oneDark : []),
      keymap.of([{ key: "Mod-Enter", run: () => { draw(); return true; } }]),
      EditorView.updateListener.of(u => { if (u.docChanged) schedule(); }),
      EditorView.lineWrapping,
    ],
  }),
});
dark.addEventListener("change", e => view.dispatch({ effects: theme.reconfigure(e.matches ? oneDark : []) }));
const source = () => view.state.doc.toString();
const setSource = code => view.dispatch({ changes: { from: 0, to: view.state.doc.length, insert: code } });

const status = (text, state) => { $("status").textContent = text; $("dot").className = "dot " + (state || ""); };

// The compiler, the atlases mounted as @preview/notosaurus-atlas and
// @preview/notosaurus-atlas-history (both downloaded at once)
const download = url => fetch(url).then(r => { if (!r.ok) throw new Error(`${url} (${r.status})`); return r.arrayBuffer(); }).then(b => new Uint8Array(b));
const [bytes, past] = await Promise.all([download(ATLAS), download(HISTORY)]);
const archives = { "notosaurus-atlas": bytes, "notosaurus-atlas-history": past };
// (its places for the completion, read meanwhile: some 0.1 s; the past's states from the history's)
Promise.all([untar(bytes), untar(past)]).then(([files, pastFiles]) => { PLACES = indexOf(files, pastFiles); })
  .catch(e => console.warn("the atlas's places:", e));
const fonts = await Promise.all(FONTS.map(u => fetch(u).then(r => r.arrayBuffer()).then(b => new Uint8Array(b))));
const m = new MemoryAccessModel();
$typst.setCompilerInitOptions({
  getModule: () => "demo/typst_ts_web_compiler_bg.wasm",
});
// (the maps' only font, Libertinus, not Typst's every one: some 4 MB less)
$typst.use(TypstSnippet.disableDefaultFontAssets(), TypstSnippet.preloadFonts(fonts));
$typst.setRendererInitOptions({ getModule: () => "demo/typst_ts_renderer_bg.wasm" });
$typst.use(TypstSnippet.withAccessModel(m), TypstSnippet.fetchPackageBy(m, spec => archives[spec.name]));

// Drawing: as one types (a pause), the latest source only
let timer = 0, running = false, again = false, lastSvg = "";
const schedule = () => { clearTimeout(timer); timer = setTimeout(draw, 450); };
const message = e => {
  const text = String(e?.message ?? e);
  const found = [...text.matchAll(/message: "((?:[^"\\]|\\.)*)"/g)].map(x => x[1].replace(/\\"/g, '"').replace(/\\n/g, "\n"));
  return found.length ? found.join("\n") : text;
};
async function draw() {
  if (running) { again = true; return; }
  running = true;
  status("Drawing…", "busy");
  const t = performance.now();
  try {
    lastSvg = await $typst.svg({ mainContent: source() });
    $("map").innerHTML = lastSvg;
    // (a link of the code's own, javascript:…, never the page's: links.js)
    dropUnsafeLinks($("map"));
    $("error").className = ""; $("error").textContent = "";
    status(`Drawn in ${((performance.now() - t) / 1000).toFixed(2)} s`, "ok");
    $("svg").disabled = $("png").disabled = false;
  } catch (e) {
    $("error").textContent = message(e); $("error").className = "shown";
    status("The atlas refused the map: see below the code", "err");
  }
  running = false;
  if (again) { again = false; draw(); }
}

$("maps").addEventListener("change", () => {
  const m = maps.get($("maps").value);
  history.replaceState(null, "", "#example=" + m.id);
  $("title").textContent = m.title; setSource(m.code); draw();
});
$("reset").addEventListener("click", () => { const m = maps.get($("maps").value) || [...maps.values()][0]; setSource(m.code); draw(); });
const flash = (button, text) => { const old = button.textContent; button.textContent = text; setTimeout(() => (button.textContent = old), 1500); };
$("copy").addEventListener("click", async () => { try { await navigator.clipboard.writeText(source()); flash($("copy"), "Copied"); } catch { flash($("copy"), "Select and copy"); } });
$("share").addEventListener("click", async () => {
  const code = btoa(String.fromCharCode(...new TextEncoder().encode(source()))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  const url = `${location.origin}${location.pathname}#code=${code}`;
  history.replaceState(null, "", "#code=" + code);
  try { await navigator.clipboard.writeText(url); flash($("share"), "Link copied"); } catch { flash($("share"), "Link in the address bar"); }
});
const save = (blob, name) => { const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); };
const name = () => ($("maps").value || "map");
// The map as a file: the drawing shown, its script left out (typst.ts's, for the page), as XML
// (typst.ts's own text is HTML's, never a valid SVG file)
const standalone = () => {
  const svg = $("map").querySelector("svg").cloneNode(true);
  // (what typst.ts adds for the page: its script, its text-selection style and HTML parts)
  svg.querySelectorAll("script, style, foreignObject").forEach(n => n.remove());
  for (const name of ["style", "data-width", "data-height", "xmlns:h5"]) svg.removeAttribute(name);
  // (its size in points, as Typst's own SVG: 215 points, not 215 pixels)
  for (const side of ["width", "height"]) svg.setAttribute(side, parseFloat(svg.getAttribute(side)) + "pt");
  return new XMLSerializer().serializeToString(svg);
};
$("svg").addEventListener("click", () => save(new Blob([standalone()], { type: "image/svg+xml" }), name() + ".svg"));
$("png").addEventListener("click", () => {
  if (!$("map").querySelector("svg")) return;
  const img = new Image();
  img.onload = () => {
    // (sharp: some 1600 pixels wide at least)
    const scale = Math.max(3, 1600 / img.width);
    const c = document.createElement("canvas"); c.width = img.width * scale; c.height = img.height * scale;
    const g = c.getContext("2d"); g.fillStyle = "#fff"; g.fillRect(0, 0, c.width, c.height); g.drawImage(img, 0, 0, c.width, c.height);
    c.toBlob(b => save(b, name() + ".png"));
  };
  img.onerror = () => flash($("png"), "No PNG");
  img.src = URL.createObjectURL(new Blob([standalone()], { type: "image/svg+xml" }));
});

status("Loading the Typst compiler…", "busy");
await draw();
