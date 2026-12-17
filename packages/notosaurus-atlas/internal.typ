// The map of the figures' "map" family (typst_rules/map.md): countries, cities, regions,
// rivers, reliefs and waters from the atlas (made by tools/atlas.py from Natural Earth),
// never placed by the AI. A place is found by any of its names (the page's languages), a
// country by its three-letter or two-letter code too; one the atlas doesn't have stops the figure, said
// (never placed by guess). Routes and flows go from place to place, a sea route's way
// computed over the sea (ways.cbor). The frame holds the countries, regions, groups, cities,
// routes and flows asked (else the rivers, reliefs and waters); what is around drawn grey,
// cut to it.

// The files, each reading only those before it: data.typ (the atlas's files read back),
// geometry.typ, names.typ, find.typ (places by their names), ways.typ (sea routes), read.typ
// (the map's parameters), frame.typ, labels.typ, draw.typ, around.typ (locator, scale,
// legend); here one map's stages in their order, and map. Each imported whole: lib.typ and the
// tests read everything from here.

#import "data.typ": *
#import "geometry.typ": *
#import "names.typ": *
#import "find.typ": *
#import "ways.typ": *
#import "read.typ": *
#import "frame.typ": *
#import "labels.typ": *
#import "draw.typ": *
#import "around.typ": *

// One map (map's, or an inset's): its stages in their order (docs/how-it-works.md), each a
// function above, what they find handed on in one dictionary (`m`). `lenient`: what the atlas
// lacks left out, each said in `m.left-out`, the map's metadata <notosaurus-atlas-left-out>
// (`tell`: always, an empty list too; an inset's, only when it left anything out)
// `zoom`: its crowded marks in zoom insets (zoom-areas), under it with the far lands' insets
// `far` (each a function of the insets' width and height drawing one); `zoomed`: a zoom inset's
// own (its frame and projection, its towns and peaks: zoom-areas'), its other places' names
// left to the map (`silent`), no legend (`legend`: the map's says it)
#let one-map(countries: (), cities: (), regions: (), rivers: (), reliefs: (), waters: (), groups: (),
  routes: (), flows: (), year: none, pole: none, labels: true, values: (:), unit: none, zones: (),
  names: auto, frame: none, points: (), lines: (), icon: auto, width: 8cm, height: 7cm, least: 4, borders: none,
  lang: auto, silent: (:), numbers: (:), locator: false, scale: false, north: false, parallels: false, grid: false, hatch: false,
  shades: none, detail: 1pt, lenient: false, tell: true, zoom: false, far: (), zoomed: none, legend: true, projection: auto) = context {
  if type(north) != bool { panic("north is true (a north arrow under the map) or false, not " + repr(north)) }
  if north and pole != none {
    panic("a map centered on a pole has no one north (it lies toward the pole, or away from it): north: false")
  }
  // (a place asked whose name is not written: drawn, its name left out, `silent` by its kind)
  let quiet(kind, name) = name in silent.at(kind, default: ())
  // (a place asked marked: its number or letter in a white box, in place of its name, always
  // written: an exercise's map; none when not. In its kind's ink, as its name would be: a
  // river's blue, a relief's brown, never taken for its neighbour's)
  let number-of(kind, name) = if type(name) == str { numbers.at(kind, default: (:)).at(name, default: none) }
  let mark-inks = (countries: luma(40), cities: black, regions: luma(40), rivers: rgb("#1f5a8f"),
    reliefs: rgb("#6b4a1f"), waters: rgb("#1f5a8f"))
  let numbered(n, kind) = box(fill: white, stroke: 0.6pt + mark-inks.at(kind), radius: 2.5pt, inset: (x: 1.6pt, y: 1.2pt),
    text(7pt, weight: "bold", fill: mark-inks.at(kind), str(n)))
  let lang = map-language(lang, locator, scale, parallels, pole)
  // The states drawn: a past year's (the past's borders, given by notosaurus-atlas-history's
  // map), else today's countries; handed to each stage by a function, as the past's borders are
  // (an argument is hashed at each call, a function's captures once: never the whole atlas)
  let all = year-borders(year, borders)
  // (the values' unit, `value-unit`: the map's own `unit` is the length of an atlas unit; the map's
  // own icons, unless a function of the document's draws them)
  let m = (lang: lang, quiet: quiet, number-of: number-of, numbered: numbered, shades: shades, year: year, pole: pole,
    projection-asked: projection, past: year != none and year < today-from, s: atlas-scale,
    states: () => all, borders: () => borders, values: values, value-unit: unit, hatch: hatch,
    draw-icon: if icon == auto { atlas-icon } else { icon }, own-icons: icon == auto, lenient: lenient, left-out: ())
  // Each name found in the atlas, never guessed
  m += read-shown(m, countries, regions, groups)
  m += read-zones(m, zones)
  m += area-colours(m)
  m += read-towns(m, cities, values, points)
  // (a zoom inset: the towns the map gave it, found there)
  if zoomed != none { m += (towns: zoomed.towns, town-icons: zoomed.town-icons) }
  let (traced, left) = read-lines-and-left(lines, lenient: lenient)
  m += (traced: traced, left-out: m.left-out + left)
  m += read-moving(m, routes, flows)
  m += route-colours(m)
  m += find-places(m, rivers, reliefs, waters)
  // (a zoom inset: of the peaks, its own)
  if zoomed != none { m += (lands: m.lands.filter(l => l.item.c not in ("peak", "volcano") or l.name in zoomed.peaks)) }
  // The frame, the projection (a grid's labels around the map: the map within the rest; a zoom
  // inset's: its own, zoom-areas', no grid)
  m += (room: grid-room(grid, lang, pole))
  // (the insets under it as wide as the map asked, its grid's labels' room too)
  let outer = width
  let (width, height) = (width - m.room.left - m.room.right, height - m.room.top - m.room.bottom)
  if zoomed == none {
    m += frame-boxes(m, frame)
    m += frame-extent(m, least)
  } else {
    let (frame, k, cx, cy, w, h, ..) = zoomed
    m += (boxes: (frame,), framed: true, k: k, cx: cx, cy: cy, w: w, h: h)
  }
  if m.moving and pole == none and not m.framed { m += names-room(m, width, height) }
  m += map-projection(m, width, height)
  // (its pole as the projection found it: Antarctica's, on `projection: auto`)
  let pole = m.pole
  m += map-grid(m, grid)
  m += map-clip(m + (detail: detail))
  m += map-page(m)
  m += map-outlines(m)
  m += fine-places(m)
  // Marks too close to be told apart: enlarged in zoom insets (none with routes, flows or
  // circles, nor centred on a pole: map refuses one asked there), each inset as wide as the
  // far lands' and half the map at most (it may lie in a corner of it), its height three
  // quarters of that, two fifths of the map's at most, their number found first
  let gutter = 4pt
  // (an inset's width with its frame, and its map's height)
  let inset-size(n) = {
    let columns = calc.min(n, 3)
    let iw = (outer - gutter * (columns - 1)) / calc.max(columns, 2)
    (iw, calc.min((iw - 4pt) * 0.75, m.bh / 2))
  }
  // (on a conic's, Lambert's or Equal Earth's plane too, the inset its own, equirectangular: Europe
  // on its conic, Paris, Versailles and Saint-Denis in an inset; never centred on a pole)
  let zoom = if zoomed != none or pole != none or m.moving or values != (:) { false } else { zoom }
  let zoom-size(n) = {
    let iw = calc.min(inset-size(n).at(0), m.bw / 2) - 4pt
    (iw, calc.min(iw * 0.75, m.bh * 0.4))
  }
  let zoom-sized = zoom-size(far.len() + 1)
  let found = zoom-areas(m, zoom, zoom-sized)
  if found.zooms.len() > 1 {
    zoom-sized = zoom-size(far.len() + found.zooms.len())
    found = zoom-areas(m, zoom, zoom-sized)
  }
  m += found + (zoomed: zoomed)
  // The names wanted, then placed
  m += town-labels(m)
  m += area-labels(m)
  m += (curves: flow-curves(m))
  m += flow-labels(m)
  m += passed-labels(m, cities, waters, reliefs)
  m += (wanted: country-labels(m, countries-to-name(m, m.countries-kept, names)))
  // (each zoom's letter beside its rectangle, placed as a name, always written: A, B…, its
  // inset's title the same letter)
  m += (wanted: m.wanted + m.zooms.zip(m.zoom-frames).map(((z, (x, y, w, h))) => (at: (x + w / 2, y + h / 2),
    dot: true, zoom: true, crowd: true, mark: calc.max(w, h) / 2, body: text(8pt, weight: "bold", z.letter))))
  m += place-names(m, labels)
  m += grid-labels(m)
  // The shapes, from the back to the front
  m += map-styles(m, hatch)
  let drawn = box(width: m.bw, height: m.bh, clip: true, fill: m.water, {
    draw-land(m)
    draw-regions(m)
    draw-shaded-shapes(m)
    draw-zones(m)
    if zoomed != none { draw-context(m) }
    draw-outlines(m)
    draw-circles(m)
    draw-waters(m)
    draw-world-edge(m)
    draw-grid(m, parallels)
    if parallels { draw-parallels(m) }
    draw-routes(m)
    draw-flows(m)
    draw-marks(m)
  })
  // Its zoom insets, each framed as its rectangle on the map, titled by its letter and its place
  // (« A · Île-de-France »), how much it enlarges in its corner (×4: no word, any language; a
  // scale bar too when the map has one, in its own kilometres), its places named in it alone: in
  // the map's corners when they hide nothing of it (zoom-corners), two thin lines from its
  // rectangle to it, else under it, after the far lands' insets
  let zoom-insets = m.zooms.map(z => {
    let inner = one-map(countries: countries, regions: regions, rivers: rivers, reliefs: reliefs, waters: waters, groups: groups,
      zones: zones, lines: lines, year: year, labels: labels, names: false, icon: icon, borders: borders, lang: lang,
      silent: (countries: countries, cities: silent.at("cities", default: ()), regions: regions, rivers: rivers,
        reliefs: reliefs.filter(n => n not in z.peaks), waters: waters),
      numbers: numbers, hatch: hatch, shades: shades, detail: detail, lenient: lenient, tell: false, scale: scale,
      zoomed: z, legend: false, width: zoom-sized.at(0), height: zoom-sized.at(1))
    let title = text(7.5pt, weight: "bold", z.letter + if z.title != none { " · " + z.title })
    let times = text(7pt, fill: luma(90), "×" + str(z.times))
    // (its title on one line: the inset as wide as it, when its map is narrower)
    let wide = calc.max(measure(inner).width, measure(title).width + 4pt + measure(times).width)
    block(stroke: zoom-ink, fill: white, inset: 2pt, breakable: false, stack(spacing: 2pt,
      box(width: wide, std.grid(columns: (1fr, auto), column-gutter: 4pt, title, times)), inner))
  })
  let corners = if locator or zoom-insets.len() == 0 { none } else { zoom-corners(m, zoom-insets.map(measure)) }
  let drawn = if corners == none { drawn } else {
    box(width: m.bw, height: m.bh, {
      place(top, drawn)
      for (b, (x, y), frame) in zoom-insets.zip(corners, m.zoom-frames) {
        let size = measure(b)
        for (a, c) in zoom-leads(frame, (x, y, size.width, size.height), m.placed) {
          place(line(start: a, end: c, stroke: 0.4pt + luma(60)))
        }
        place(top, dx: x, dy: y, b)
      }
    })
  }
  let under = if corners == none { zoom-insets } else { () }
  // Around the map: the locator, the grid's labels (outside the frame: never under a corner's
  // inset), the scale, the legend
  let drawn = if not locator or pole != none { drawn } else { add-locator(drawn, m) }
  let drawn = add-grid(drawn, m)
  // (a scale on a map of less than 80° of latitude, or centred on a pole; a north arrow asked)
  let scaled = scale and not (pole == none and m.h > 80 * m.s)
  let drawn = if not scaled and not north { drawn } else { add-scale(drawn, m, scale: scaled, north: north) }
  let drawn = if legend { add-legend(drawn, m) } else { drawn }
  let drawn = if lenient and (tell or m.left-out.len() > 0) { drawn + [#metadata(m.left-out)<notosaurus-atlas-left-out>] } else { drawn }
  // Under it, its insets: the far lands' (map's), then the zooms' no corner took
  let n = far.len() + under.len()
  if n == 0 { return drawn }
  let iw = inset-size(n).at(0)
  let ih = calc.min((iw - 4pt) * 0.75, measure(drawn).height / 2)
  // (the map in a context of its own, as when map laid the far lands' insets out: their pages
  // the same to the pixel)
  stack(spacing: 6pt, context drawn, std.grid(columns: calc.min(n, 3), gutter: gutter, ..far.map(f => f(iw, ih)), ..under))
}

// American spellings, as Typst itself writes them (color, center), taken for the British ones
// the atlas writes (colour, centre): an item's key (a group's, a zone's, a route's, a flow's,
// the shades'), the other its own; both given, refused
#let american = (color: "colour", center: "centre")
#let in-british(item) = if type(item) == array { item.map(in-british) } else if type(item) != dictionary { item } else {
  let item = item
  for (us, uk) in american {
    if us in item {
      if uk in item { panic("\"" + us + "\" and \"" + uk + "\" are the same, given twice: one of them") }
      item.insert(uk, item.remove(us))
    }
  }
  item
}

// countries: shown white and framed (names or codes); cities: a red dot each; regions: of
// the countries shown, coloured, their country's others outlined; rivers: blue lines;
// reliefs (mountains, deserts, plains, peninsulas, islands) and waters (oceans, seas, gulfs,
// straits, canals, lakes): coloured, a ring when too small to see; groups: countries or regions (of a country shown or grouped) coloured by
// group, one colour each, a legend under the map, all framed; routes: (name, places, by: "sea"
// or "land"), each its way in its colour with arrows; flows: (from, to, kind, value, label),
// a curved arrow each, its kind's colour, as wide as its value; routes and flows in the
// legend, framed; each named when labels; grid: meridians and parallels at a step, labelled in
// degrees around the map; width, height: the most the map takes
#let map(countries: (), cities: (), regions: (), rivers: (), reliefs: (), waters: (), groups: (),
  zones: (), routes: (), flows: (), circles: none, points: (), lines: (), frame: none, pole: none, year: none,
  labels: auto, insets: true, zoom: auto, locator: false, scale: false, north: false, parallels: false, grid: false, print: "color", icon-set: auto,
  width: 8cm, height: 7cm, lang: auto, borders: none, shades: none, detail: 1pt, lenient: false, projection: auto) = {
  let (groups, zones, routes, flows, shades) = (groups, zones, routes, flows, shades).map(in-british)
  let print = if print == "color" { "colour" } else { print }
  // (the least distance between two points of an outline on the page: finer, heavier)
  if type(detail) != length or detail.em != 0 or detail.abs <= 0pt {
    panic("detail is a length on the page, the least between two points of an outline: 1pt by default, 2pt lighter (coasts a little smoother), not " + repr(detail))
  }
  if print not in ("colour", "bw") {
    panic("print is \"color\" (or \"colour\") or \"bw\" (a page printed in black and white: each group and zone a black pattern), not " + repr(print))
  }
  if type(lenient) != bool {
    panic("lenient is true (a name or a small option the atlas lacks left out, the rest drawn, each said in the map's metadata <notosaurus-atlas-left-out>) or false (refused, said), not " + repr(lenient))
  }
  // (a grid: its step in degrees, or true, chosen for the map)
  if type(grid) != bool and (type(grid) not in (int, float) or grid <= 0 or grid > 90) {
    panic("grid is true (meridians and parallels at a step chosen for the map, each labelled in degrees on its edges), a step in degrees, more than 0 and 90 at most (grid: 10), or false, not " + repr(grid))
  }
  // (the projection: auto, the map's choice, an Albers conic on a large frame of the middle
  // latitudes, Lambert's azimuthal equal-area on another continent, Equal Earth on the world;
  // "equirectangular", as every map was before; "albers", "lambert" or "equal-earth" asked on
  // any frame)
  if projection not in (auto, "equirectangular", "albers", "equal-earth", "lambert") {
    panic("projection is auto (the map's choice: an Albers conic on a large frame of the middle latitudes, Lambert's azimuthal equal-area on another continent, Equal Earth on the world, else equirectangular), \"equirectangular\", \"albers\", \"lambert\" or \"equal-earth\", not " + repr(projection))
  }
  if projection in ("albers", "equal-earth", "lambert") and pole != none { panic("a map centered on a pole is azimuthal: projection: auto") }
  // (a zoom asked: an equirectangular map, its insets' rectangles drawn on it)
  let projection = if projection == auto and type(zoom) in (str, array) { "equirectangular" } else { projection }
  if type(insets) != bool { panic("insets is true (far lands each in an inset under the map) or false (where they lie), not " + repr(insets)) }
  // (a zoom: auto, the map's choice; false, none; a place's name or several, one asked)
  if zoom != auto and zoom != false and type(zoom) != str and not (type(zoom) == array and zoom.len() > 0 and zoom.all(z => type(z) == str)) {
    panic("zoom is auto (marks too close to be told apart enlarged in an inset under the map), false (none) or the places of one, by their names: zoom: (\"Paris\", \"La Défense\"); not " + repr(zoom))
  }
  if type(zoom) in (str, array) and (routes.len() + flows.len() > 0 or circles != none or pole != none) {
    panic("a zoom inset enlarges a map's cities, points and peaks: none on a map with routes, flows or circles, nor centered on a pole (zoom: auto or false)")
  }
  // (a zoom asked on a projection asked: refused, said, as with a pole, never left out unsaid)
  if type(zoom) in (str, array) and projection in ("albers", "equal-earth", "lambert") {
    panic("a zoom asked by its places is drawn on an equirectangular map: projection: auto or \"equirectangular\", or zoom: auto")
  }
  // Proportional circles: (values: a city's name and its value each, unit: as the legend writes it)
  let circle-form = "circles is (values: (\"Tokyo\": 37.4, \"Delhi\": 32.9), unit: \"million people\"): each city's value, or population(\"Tokyo\", \"Delhi\"), and its unit as the legend writes it"
  let (values, unit) = if circles == none { ((:), none) } else {
    if type(circles) != dictionary or "values" not in circles or "unit" not in circles { panic(circle-form) }
    for key in circles.keys() {
      if key not in ("values", "unit") { panic("circles holds values and a unit, not \"" + key + "\"") }
    }
    if type(circles.values) != dictionary { panic(circle-form + "; values not " + repr(circles.values)) }
    (circles.values, circles.unit)
  }
  // Shades (a choropleth): each country's or region's value, their unit as the legend writes
  // it, in classes: `breaks` their bounds (the lesson's: 50, 100, 200), else `classes` (4 by
  // default) of about as many places each, their bounds rounded to two figures; `centre`, a
  // value the classes diverge from (an average, zero, a threshold): those under it in one
  // colour, those over it in another, each darker the further it lies; with `classes`, a bound
  // itself, the classes shared between its two sides by how many places each has. Nine
  // classes at most, six in black and white (greys further apart than that are not told apart)
  let most = if print == "bw" { 6 } else { 9 }
  let shade-form = ("shades is (values: (\"France\": 120, \"Spain\": 94), unit: \"inhabitants per km²\"): each country's or region's value, and their unit as the legend writes it; classes: 2 to "
    + str(most) + " (4 by default" + if print == "bw" { "; 6 at most in black and white: grays further apart are not told apart" } else { "" }
    + "), or breaks: (50, 100, 200), the classes' bounds; center: a value the classes diverge from (an average, 0); or a GeoJSON's features, shape: json(\"….geojson\"), their values by their name or value: \"density\", the property holding them")
  let shades = if shades == none { none } else {
    if type(shades) != dictionary or "unit" not in shades or ("values" not in shades and "value" not in shades) { panic(shade-form) }
    for key in shades.keys() {
      if key not in ("values", "unit", "classes", "breaks", "centre", "shape", "key", "value") { panic("shades holds values, a unit, classes or breaks, a center, and a shape, its key and its value, not \"" + key + "\"") }
    }
    let vals = shades.at("values", default: none)
    // (a shape of one's own: its features shaded, each its parts; its value by its name in
    // `values`, the property `key`'s ("name" by default), or its own, the property `value` names)
    let shapes = none
    let key = none
    // (its features a lenient map left out, read-shown listing them: a name, or a value, lacking)
    let skipped = ()
    if "shape" in shades {
      let what = "the shades' shape"
      if "value" in shades and "values" in shades { panic(what + ": values (each feature's, by its name) or value (the property holding them), not both") }
      if type(vals) == str { panic(what + ": values are each feature's, by its name, (\"Lot\": 25); the property holding them is value: " + repr(vals)) }
      key = shades.at("key", default: if "value" in shades { none } else { "name" })
      if key != none and type(key) != str { panic(what + ": key is the name of the property naming its features, not " + repr(key)) }
      // (a feature with no polygon draws nothing: left out before its name is asked)
      let features = if key == none {
        geojson-features(shades.shape, what, ("Polygon", "MultiPolygon")).enumerate().map(((i, f)) => (value: str(i + 1)) + f)
          .filter(f => f.parts.len() > 0)
      } else {
        let (found, l) = geojson-by-and-left(shades.shape, what, ("Polygon", "MultiPolygon"), key, lenient: lenient)
        skipped += l
        found
      }
      if features.len() == 0 and skipped.len() == 0 { geojson-none(shades.shape, what, ("Polygon", "MultiPolygon")) }
      if "value" in shades {
        // (a feature without that property, or none a number, left out: no value, no shade;
        // lenient, said. A number written as text, "12.5", as a file made from a table gives it, taken)
        let property = shades.value
        if type(property) != str { panic(what + ": value is the name of the property holding each feature's value, not " + repr(property)) }
        let number(v) = if type(v) in (int, float) { v } else if type(v) == str and v.trim().match(regex("^-?[0-9]+(\.[0-9]+)?$")) != none {
          float(v.trim())
        } else { none }
        let valued = features.filter(f => number(f.properties.at(property, default: none)) != none)
        skipped += features.filter(f => number(f.properties.at(property, default: none)) == none).map(f => left-out("feature", f.value,
          what + ": its feature " + repr(f.value) + " has no number as its property " + repr(property) + ", " + repr(f.properties.at(property, default: none))))
        features = valued
        if features.len() == 0 { panic(what + ": no feature has a number as its property " + repr(property)) }
        vals = features.map(f => (f.value, number(f.properties.at(property)))).to-dict()
      }
      // (each feature's parts by its name: a name in values no feature has said, or left out, as the map reads them)
      shapes = features.map(f => (f.value, f.parts)).to-dict()
    } else if "key" in shades or "value" in shades {
      panic("shades' key and value name properties of its shape's features: shape: json(\"….geojson\"), value: \"density\"")
    }
    if type(vals) != dictionary or vals.len() == 0 or vals.values().any(v => type(v) not in (int, float)) {
      panic(shade-form + "; values not " + repr(vals))
    }
    if type(shades.unit) not in (str, content) { panic(shade-form + "; unit not " + repr(shades.unit)) }
    let centre = shades.at("centre", default: none)
    if centre != none and type(centre) not in (int, float) { panic(shade-form + "; center not " + repr(centre)) }
    let breaks = shades.at("breaks", default: none)
    if breaks == none {
      let k = shades.at("classes", default: 4)
      if type(k) != int or k < 2 or k > most { panic(shade-form + "; classes not " + repr(k)) }
      // (a bound rounded to two figures: 1234 → 1200, 0.0456 → 0.046)
      let nice(x) = if x == 0 { 0 } else {
        let d = calc.floor(calc.log(calc.abs(x)))
        calc.round(x / calc.pow(10.0, d - 1)) * calc.pow(10.0, d - 1)
      }
      // (the bounds of `k` classes of about as many of `sorted` each)
      let quantiles(sorted, k) = range(1, k).map(j => nice(sorted.at(calc.min(sorted.len() - 1, calc.floor(j * sorted.len() / k)))))
      let sorted = vals.values().sorted()
      let n = sorted.len()
      let under = sorted.filter(v => centre != none and v < centre)
      breaks = if under.len() == 0 or under.len() == n {
        quantiles(sorted, k)
      } else {
        // (each side its share of the classes, one at least: its bounds among its own places)
        let k-under = calc.max(1, calc.min(k - 1, int(calc.round(k * under.len() / n))))
        let over = sorted.slice(under.len())
        (quantiles(under, k-under).filter(x => x < centre) + (centre,)
          + quantiles(over, k - k-under).filter(x => x > centre))
      }
      // (the lowest class never empty, a bound never twice)
      breaks = breaks.dedup().filter(x => x > sorted.first())
    } else {
      if "classes" in shades { panic("shades takes classes or breaks, not both") }
      if (type(breaks) != array or breaks.len() < 1 or breaks.len() > most - 1 or breaks.any(x => type(x) not in (int, float))
        or range(1, breaks.len()).any(j => breaks.at(j) <= breaks.at(j - 1))) {
        panic(shade-form + "; breaks (one to " + str(most - 1) + " numbers, rising) not " + repr(breaks))
      }
    }
    (values: vals, unit: shades.unit, breaks: breaks, centre: centre, shapes: shapes, key: key, skipped: skipped)
  }
  // (one place by its name alone, or its dictionary alone: countries: (name: "France", label: 1))
  let countries = if type(countries) in (str, dictionary) { (countries,) } else { countries }
  let regions = if type(regions) in (str, dictionary) { (regions,) } else { regions }
  // (the largest cities asked: (largest: 5) alone or among the cities named, those of the
  // countries shown, grouped or in a zone; today's countries': a past year's map names its own)
  let largest(item) = type(item) == dictionary and "largest" in item
  let cities = if type(cities) in (str, dictionary) { (cities,) } else { cities }
  if cities.any(largest) {
    if year != none and year < today-from {
      panic("the largest cities are today's countries': on a map of " + str(year) + ", name the cities")
    }
    let listed(v) = if type(v) in (str, dictionary) { (v,) } else { v }
    let of-each(v) = (if type(v) == dictionary { (v,) } else { v }).map(g => listed(g.at("countries", default: ()))).join(default: ())
    let named = countries + of-each(groups) + of-each(zones)
    let codes = named.map(n => if type(n) == dictionary { n.at("name", default: none) } else { n }).filter(n => type(n) == str)
      .map(n => { let c = country-code(n); if c != none { (c,) } else { area-codes(n) } }).filter(c => c != none).join(default: ()).dedup()
    cities = cities.map(c => if largest(c) { largest-cities(c, codes) } else { (c,) }).join(default: ())
  }
  // (one river, relief or water by its name alone, as one country: rivers: "Loire")
  let (rivers, reliefs, waters) = (rivers, reliefs, waters).map(v => if type(v) in (str, dictionary) { (v,) } else { v })
  let read = read-labels(labels, (countries: countries, cities: cities, regions: regions, rivers: rivers,
    reliefs: reliefs, waters: waters))
  let (countries, cities, regions, rivers, reliefs, waters) = label-kinds.map(kind => read.names.at(kind))
  if year != none and type(year) != int {
    panic("year is a whole number, year: 1914, not " + repr(year))
  }
  let one = one-map.with(rivers: rivers, reliefs: reliefs, waters: waters, groups: groups, routes: routes,
    flows: flows, year: year, pole: pole, labels: read.on, unit: unit, names: read.countries, icon: icon-set, borders: borders,
    lang: lang, silent: read.silent, numbers: read.numbers, parallels: parallels, hatch: print == "bw", shades: shades,
    detail: detail, lenient: lenient, projection: projection)
  let whole() = one(countries: countries, cities: cities, regions: regions, values: values, zones: zones, frame: frame,
    points: points, lines: lines, width: width, height: height, locator: locator, scale: scale, north: north, grid: grid, zoom: zoom)
  if (not insets or year != none or pole != none or routes.len() + flows.len() + groups.len() + zones.len() + points.len() + lines.len() > 0
    or values != (:) or frame != none or shades != none) { return whole() }
  let held = countries.map(n => country-code(n)).filter(c => c != none)
  // Far: a country's part ("t") its country's frame does not nearly reach (taken in, that
  // frame would grow by more than a tenth one way: Hawaii, not Kaliningrad beside Russia), or a
  // land it holds ("o") whose frame lies farther than 3° from the country's (the Faroes, not
  // Jersey), the country shown too; asked in countries, or in regions (Guadeloupe among France's)
  let far-from(code) = {
    let c = atlas.countries.at(code)
    let of = c.at("o", default: none)
    if of == none or of not in held { return false }
    let (a, b) = (c.f, atlas.countries.at(of).f)
    if "t" in c {
      let grown(i, j) = (calc.max(a.at(j), b.at(j)) - calc.min(a.at(i), b.at(i))) / calc.max(b.at(j) - b.at(i), 1)
      return grown(0, 2) > 1.1 or grown(1, 3) > 1.1
    }
    calc.max(a.at(0) - b.at(2), b.at(0) - a.at(2), a.at(1) - b.at(3), b.at(1) - a.at(3)) > 3 * atlas.scale
  }
  // (a region of a country shown stays one, coloured among the others: Hawaii among the states;
  // one the atlas has as a country, a part or a land of one shown, is far as it would be among
  // the countries: Greenland among Denmark's regions)
  let asked = countries + regions.filter(n => type(n) == str and region-of(n, held) == none and country-code(n) != none)
  let far = asked.filter(n => type(n) == str and country-code(n) != none and far-from(country-code(n)))
  // (and a far part drawn whenever its country is ("w": a part like its main land, Alaska and
  // Hawaii among the states), asked or not, as a school atlas draws the United States)
  for (code, c) in atlas.countries.pairs() {
    if "w" in c and far-from(code) and not far.any(n => country-code(n) == code) { far.push(name-in(c, "en")) }
  }
  // (and a far part a city asked is in, a degree around it: Cayenne's French Guiana beside
  // France, never the main map stretched across the ocean to it)
  let within-of(c, code) = {
    let b = atlas.countries.at(code).b
    c.x >= b.at(0) - atlas.scale and c.x <= b.at(2) + atlas.scale and c.y >= b.at(1) - atlas.scale and c.y <= b.at(3) + atlas.scale
  }
  let parts = if held.len() == 0 or cities.len() == 0 { () } else { atlas.countries.keys().filter(far-from) }
  for name in cities.filter(n => type(n) == str) {
    let i = city-index(name, held)
    if i == none { continue }
    let part = parts.find(code => within-of(atlas.cities.at(i), code))
    if part != none and not far.any(n => country-code(n) == part) { far.push(name-in(atlas.countries.at(part), "en")) }
  }
  if far.len() == 0 { return whole() }
  // Each city in the inset whose land holds it (a degree around), else the main map's
  let home(name) = {
    let i = city-index(name, held)
    if i == none { return none }
    far.find(n => within-of(atlas.cities.at(i), country-code(n)))
  }
  let homes = cities.map(home)
  // Each river, relief or water in the inset whose land holds it (its box within the land's, a
  // degree around: the Yukon in Alaska's), else the main map's: an inset given the main map's
  // (the Mississippi) was framed on them, its land a speck
  let held-boxes = held.map(code => atlas.countries.at(code).b)
  let near = (calc.min(..held-boxes.map(b => b.at(0))), calc.min(..held-boxes.map(b => b.at(1))),
    calc.max(..held-boxes.map(b => b.at(2))), calc.max(..held-boxes.map(b => b.at(3))))
  let place-homes(names, file, what) = {
    if names.len() == 0 { return () }
    let all = places-file(file)
    names.map(name => if type(name) != str { none } else {
      let found = in-lookup(all, name, what, near)
      // (lenient: one the atlas lacks left out on the main map, said there)
      if refused(found) and lenient { return none }
      let b = sure(found).b
      far.find(n => {
        let l = atlas.countries.at(country-code(n)).b
        (b.at(0) >= l.at(0) - atlas.scale and b.at(2) <= l.at(2) + atlas.scale
          and b.at(1) >= l.at(1) - atlas.scale and b.at(3) <= l.at(3) + atlas.scale)
      })
    })
  }
  let in-place(names, homes, n) = names.zip(homes).filter(((_, h)) => h == n).map(((x, _)) => x)
  let (river-homes, relief-homes, water-homes) = (
    place-homes(rivers, "rivers.cbor", "river"), place-homes(reliefs, "reliefs.cbor", "relief"),
    place-homes(waters, "waters.cbor", "water"))
  // (each inset half the map's width at most, and half its main map's height: one alone, Hawaii
  // under the United States, was as large as the map, taller than it; laid out by the main
  // map's one-map, its zoom insets beside them: each a function of its width and height)
  let far-inset(n) = (iw, ih) => block(stroke: 0.5pt + luma(110), inset: 2pt, breakable: false, stack(spacing: 2pt,
    context {
      let lang = if lang == auto { text.lang } else { lang }
      text(7.5pt, weight: "bold", label-of(n, atlas.countries.at(country-code(n)), if lang in languages { lang }))
    },
    one(countries: (n,), cities: cities.zip(homes).filter(((_, h)) => h == n).map(((c, _)) => c),
      rivers: in-place(rivers, river-homes, n), reliefs: in-place(reliefs, relief-homes, n),
      waters: in-place(waters, water-homes, n), width: iw - 4pt, height: ih, least: 0.5, tell: false),
  ))
  one(countries: countries.filter(n => n not in far), regions: regions.filter(n => n not in far),
    cities: cities.zip(homes).filter(((_, h)) => h == none).map(((c, _)) => c), width: width, height: height,
    locator: locator, scale: scale, north: north, grid: grid, rivers: in-place(rivers, river-homes, none),
    reliefs: in-place(reliefs, relief-homes, none), waters: in-place(waters, water-homes, none),
    zoom: zoom, far: far.map(far-inset))
}
