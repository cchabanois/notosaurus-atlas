// The atlas's files read back (tools/atlas.py made them): outlines stored by delta or in arcs,
// the files of places, the atlas itself, a past year's borders (the history package's), the
// map's own icons. Read by the other files (internal.typ: in what order).

// A degree of latitude in kilometres (the Earth's mean, a meridian's degree): the scale bar's,
// the zoom insets' finest scale
#let KM-PER-DEGREE = 111.2

// Every outline is stored by delta (tools/atlas.py's delta: a ring or a line flat, its first
// point, then each point's difference to the one before): read back once, as its file is read
// (each function below called again with the same file: Typst's memo, no second reading)
#let unring(flat) = {
  let (x, y) = (0, 0)
  let out = ()
  for p in flat.chunks(2) {
    x += p.at(0)
    y += p.at(1)
    out.push((x, y))
  }
  out
}

// A place with its rings ("r") and lines ("l") read back; a river's course through its
// reservoirs ("h": each a year and its lines) too
#let unpack(item) = {
  if "r" in item { item.r = item.r.map(unring) }
  if "l" in item { item.l = item.l.map(unring) }
  if "h" in item { item.h = item.h.map(under => (y: under.y, l: under.l.map(unring))) }
  item
}

// A file of places (rivers.cbor, reliefs.cbor, waters.cbor), read back
#let places-file(name) = cbor(name).enumerate().map(((i, item)) => unpack(item) + (index: i))

// A file of places' lines and rings for a regional map (fine/rivers.cbor…: tools/atlas.py's):
// each place's, by its place in its own file (`index`), empty when it has none finer; read back
// one by one (`unpack`), only those a map draws (the world's rivers unpacked took half a second)
#let fine-places-file(name) = cbor("fine/" + name)

// Places whose rings are stored in arcs (tools/atlas.py's arced: a border two rings share, one
// arc, stored once), read back: the arcs' points (each by delta from the one before, the arcs
// one after the other), then each ring ("r": its arcs, ~i arc i backwards) its arcs' points,
// each arc's first (the one before's last) once, its last (its first again) left out; their
// lines ("l", a past state's) by delta, as unpack reads them. Only the arcs up to the last one
// the items name read (each by delta from the one before: those after it are not needed), so
// that a file's first rings come back alone (fine-outline: a country's own, its regions' after)
// (one call for a file's places, loops within: a function called for each ring, or a closure,
// given the arcs, would have Typst hash them all at each call)
#let arced(items, flat) = {
  let needed = 0
  for item in items {
    for refs in item.at("r", default: ()) {
      for i in refs { needed = calc.max(needed, if i >= 0 { i + 1 } else { -i }) }
    }
  }
  let arcs = ()
  let (x, y) = (0, 0)
  for arc in flat.slice(0, needed) {
    let points = ()
    for p in arc.chunks(2) {
      x += p.at(0)
      y += p.at(1)
      points.push((x, y))
    }
    arcs.push(points)
  }
  let out = ()
  for item in items {
    if "r" in item {
      let rings = ()
      for refs in item.r {
        let points = ()
        for i in refs {
          let arc = if i >= 0 { arcs.at(i) } else { arcs.at(-1 - i).rev() }
          points += if points.len() == 0 { arc } else { arc.slice(1) }
        }
        rings.push(points.slice(0, -1))
      }
      item.r = rings
    }
    if "l" in item { item.l = item.l.map(unring) }
    out.push(item)
  }
  out
}

// A country's regions (regions/<code>.cbor), read back; its outline as they draw it (their
// union's outer rings: "outline"), none in a file made before it
#let regions-file(code) = {
  let file = cbor("regions/" + code + ".cbor")
  let flat = file.remove("arcs")
  let (outline, ..all) = arced((file.at("outline", default: (r: ())), ..file.units, ..file.groups), flat)
  file.outline = outline.r
  file.units = all.slice(0, file.units.len())
  file.groups = all.slice(file.units.len())
  file
}

// Outlines by code (coarse.cbor, a past layer's coarse), read back
#let unpacked-outlines(data) = data.pairs().map(((code, rings)) => (code, rings.map(unring))).to-dict()

// The atlas: its countries as stored, their rings ("r") by delta, read back only where a map
// draws or measures one (`country-rings`: all the world's read back with the atlas took a third
// of a second a map, a regional or a past one reading few or none); the lakes, a thousand, read
// back only those a map's frame meets (draw.typ's)
#let atlas = cbor("atlas.cbor")

// A country's rings, read back: today's (atlas.countries') stored by delta, each ring read back
// once (unring's memo); a past state's read back already (year-borders: `arced`), as they are
// (the country given, never the atlas: a function naming `atlas` hashes it whole at each call)
#let country-rings(c) = c.r.map(ring => if type(ring.first()) == array { ring } else { unring(ring) })

// A country's outlines for a regional map (fine/<code>.cbor, tools/atlas.py's: simplified
// finer, a border two share one line as ever): its own rings (`r`); its regions' units' and
// groups' rings in regions/<code>.cbor's order (`u`, `g`), the outline they make (`o`) and the
// waters it closes (`h`), read by fine-regions; all in arcs (`arcs`, a border stored once:
// `arced`), its own rings' first. Its own alone, the regions' left packed: a map drawing the
// country, not its regions, reads only their arcs (Canada's file some 21,000 points of regions
// besides)
#let fine-outline(code) = {
  let file = cbor("fine/" + code + ".cbor")
  if "r" not in file { return () }
  arced(((r: file.r),), file.arcs).first().r
}

// A country's regions as a regional map draws them: regions-file's, each its fine rings (the
// same places, names and boxes); a country without fine ones, as they are. `near`: the map's
// frame (west, south, east, north), only the regions it meets read fine (their arcs and those
// before them), the others as they are (Canada's thirteen at 0.01° unpacked, for a map of Nova
// Scotia, took 0.7 s)
#let fine-regions(code, near: none) = {
  let file = regions-file(code)
  if code not in atlas.at("fine", default: ()) { return file }
  let raw = cbor("fine/" + code + ".cbor")
  let meets(b) = near == none or (b.at(2) >= near.at(0) and b.at(0) <= near.at(2) and b.at(3) >= near.at(1) and b.at(1) <= near.at(3))
  // (the places found by their place in regions/<code>.cbor, when the fine file has as many)
  let met(found, own) = if own.len() != found.len() { () } else { range(found.len()).filter(i => meets(found.at(i).b)) }
  let (units, groups) = (raw.at("u", default: ()), raw.at("g", default: ()))
  let (in-units, in-groups) = (met(file.units, units), met(file.groups, groups))
  let empty = (r: ())
  let (outline, holes, ..fine) = arced(
    (raw.at("o", default: empty), raw.at("h", default: empty), ..in-units.map(i => units.at(i)), ..in-groups.map(i => groups.at(i))),
    raw.arcs,
  )
  for (k, i) in in-units.enumerate() { file.units.at(i).r = fine.at(k).r }
  for (k, i) in in-groups.enumerate() { file.groups.at(i).r = fine.at(in-units.len() + k).r }
  if outline.r.len() > 0 { file.outline = outline.r }
  file.holes = holes.r
  file
}

// A name as tools/atlas.py folded it (the same): lower case, its marked letters plain, its
// hyphens, apostrophes and dots spaces, its spaces single
// (the letters' table by itself: a function that names `atlas` carries the whole atlas with it,
// hashed at each call; this one only its few hundred letters)
#let letters = atlas.letters

// The past: a map of a past year is notosaurus-atlas-history's, whose map gives this one the
// borders of then (`borders`: its years, (year, from, to) each, a layer's states and coarse
// outlines by its year, the past states' names by their keys); this package alone draws today's
#let today-from = 1992

#let history-package = "notosaurus-atlas-history"

// The states of a year: those of the layer whose time it falls in (1914's from 1914 to 1918,
// 1960's from 1949 to 1991), today's from 1992; another year refused, said (never a past map
// drawn with the wrong borders)
#let year-borders(year, history) = {
  if year == none or year >= today-from { return atlas.countries }
  if history == none {
    panic("a map of " + str(year) + " needs the borders of then, which this package lacks: draw it with the map of the package " + history-package + " (its version this one's), the same map with year")
  }
  let found = history.years.find(((_, from, to)) => year >= from and year <= to)
  if found == none {
    let spans = history.years.map(((_, from, to)) => str(from) + "–" + str(to)).join(", ")
    panic("no borders of " + str(year) + " in the atlas: it has those of " + spans + " and today's (from " + str(today-from) + "); no year for another time")
  }
  // (its states' rings stored in arcs, the period's: the history's layer gives them so)
  let layer = (history.layer)(found.first())
  layer.countries.keys().zip(arced(layer.countries.values(), layer.arcs)).to-dict()
}

// The countries' coarse outlines (tools/atlas.py's coarsen), for a wide frame: today's, or
// those of the layer a year draws; read only by a map that draws them
#let coarse-outlines(year, history) = {
  if year == none or year >= today-from { return unpacked-outlines(cbor("coarse.cbor")) }
  let found = history.years.find(((_, from, to)) => year >= from and year <= to)
  unpacked-outlines((history.coarse)(found.first()))
}

// The map's own icons (`icon-set: auto`): Maki's (Mapbox, CC0 1.0; tools/icons.py), each by the
// English words a lesson names it by ("harbor", "port"); `map-icons.words` lists them all
#let map-icons = json("icons.json")

// The atlas's unit, and the atlas by a function, for one-map's stages: a function naming `atlas`
// carries the whole atlas with it, hashed once a function (a few more a compilation); these
// two carry it for them all
#let atlas-scale = atlas.scale

#let atlas-of() = atlas
