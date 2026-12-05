// The map of the figures' "map" family (typst_rules/map.md): countries, cities, regions,
// rivers, reliefs and waters from the atlas (made by tools/atlas.py from Natural Earth),
// never placed by the AI. A place is found by any of its names (the page's languages), a
// country by its three-letter or two-letter code too; one the atlas doesn't have stops the figure, said
// (never placed by guess). Routes and flows go from place to place, a sea route's way
// computed over the sea (ways.cbor). The frame holds the countries, regions, groups, cities,
// routes and flows asked (else the rivers, reliefs and waters); what is around drawn grey,
// cut to it.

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
#let places-file(name) = cbor(name).map(unpack)
// Places whose rings are stored in arcs (tools/atlas.py's arced: a border two rings share, one
// arc, stored once), read back: the arcs' points (each by delta from the one before, the arcs
// one after the other), then each ring ("r": its arcs, ~i arc i backwards) its arcs' points,
// each arc's first (the one before's last) once, its last (its first again) left out; their
// lines ("l", a past state's) by delta, as unpack reads them
// (one call for a file's places, loops within: a function called for each ring, or a closure,
// given the arcs, would have Typst hash them all at each call)
#let arced(items, flat) = {
  let arcs = ()
  let (x, y) = (0, 0)
  for arc in flat {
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
// A layer's states or today's countries, by code, read back
#let unpacked-states(data) = data.pairs().map(((code, state)) => (code, unpack(state))).to-dict()

#let atlas = {
  let data = cbor("atlas.cbor")
  data.countries = unpacked-states(data.countries)
  // (the lakes, a thousand, read back only those a map's frame meets: lib.typ's drawing)
  data
}

// A name as tools/atlas.py folded it (the same): lower case, its marked letters plain, its
// hyphens, apostrophes and dots spaces, its spaces single
// (the letters' table by itself: a function that names `atlas` carries the whole atlas with it,
// hashed at each call; this one only its few hundred letters)
#let letters = atlas.letters
#let fold(name) = {
  let plain = lower(name).clusters().map(c => letters.at(c, default: c)).join(default: "")
  plain.replace(regex("[-'’.]"), " ").replace(regex("\s+"), " ").trim()
}

#let country-code(name, all: atlas.countries) = {
  let key = fold(name)
  for (code, country) in all {
    if key in country.k { return code }
  }
  none
}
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

// A part of the world (East Asia, Latin America, the Maghreb: tools/atlas.py's AREAS): its
// countries' codes; none when the name is no part's
#let area-codes(name) = {
  let key = fold(name)
  let found = atlas.at("areas", default: ()).find(a => key in a.k)
  if found == none { none } else { found.c }
}

// What a name the map refuses is when the atlas knows it otherwise, said in the refusal (the
// next try right): a country or a country's far part, a part of the world, a region of a
// country, a state of a past year, a city; none else. `asked`: what it was asked as
#let what-is(name, asked, history: none) = {
  let key = fold(name)
  let quoted = "\"" + name + "\""
  let code = if asked == "country" { none } else { country-code(name) }
  if code != none {
    let c = atlas.countries.at(code)
    if "t" in c {
      return quoted + " is a part of " + atlas.countries.at(c.o).n.first() + " the atlas draws as a country: in countries"
    }
    return quoted + " is a country: in countries"
  }
  if area-codes(name) != none {
    return quoted + " is a part of the world, its countries in the atlas: in countries (shown), a group's countries (coloured) or a flow's from or to"
  }
  let names = cbor("names.cbor")
  let held = names.regions.at(key, default: ())
  if held.len() > 0 {
    let countries = held.map(code => atlas.countries.at(code, default: (n: (code,))).n.first())
    return quoted + " is a region of " + countries.join(", ") + ": that country in countries, it in regions"
  }
  let years = if history == none { () } else { history.states.at(key, default: ()) }
  if years.len() > 0 {
    return quoted + " is a state of the past in the atlas: year: a year of its time (the atlas has it in " + years.map(str).join(", ") + "); before 1815, today's countries on its land"
  }
  if asked != "city" and atlas.cities.any(c => key in c.k) { return quoted + " is a city: in cities" }
  none
}

// A place's name and the country it was said in, when one follows it after a comma (a name
// several places share: "San Salvador, Bahamas"); none else
#let qualified(name) = {
  let parts = name.split(",")
  if parts.len() < 2 { return (name, none) }
  let code = country-code(parts.last().trim())
  if code == none { (name, none) } else { (parts.slice(0, -1).join(",").trim(), code) }
}

// The page's languages, in the order of a place's names in each ("ln": an index in its "n")
#let languages = ("fr", "en", "de", "es", "it", "pt")
// A code a place is asked by, not a name: a country's (ESP, FR), a region's (FR-BRE), a
// Wikidata item's (Q90)
#let is-code(name) = name.match(regex("^([A-Z]{2,3}|[A-Z]{2}-[A-Z0-9]{1,3}|Q[0-9]+)$")) != none
// The name a map writes for a place asked as `written`, in `lang` (one of the page's
// languages; none: as written): a name the place has in another of them, or a code, written
// in `lang`; a name in `lang` already, or one in none of them (a former name: Königsberg,
// Bombay; a variant), as written; the country after a comma left off ("Brest, FR": Brest)
// A place's name in a language: that language's, else English's, else the first of French,
// German, Spanish, Italian and Portuguese that has one, else its source's own (the fallback a
// map writes when the atlas lacks the place's name in the page's language)
#let name-in(item, lang) = {
  if type(item) != dictionary or "n" not in item or item.n.len() == 0 { return none }
  if "ln" not in item { return item.n.first() }
  for l in (lang, "en", "fr", "de", "es", "it", "pt") {
    let j = languages.position(m => m == l)
    if j != none and item.ln.at(j) >= 0 { return item.n.at(item.ln.at(j)) }
  }
  item.n.first()
}
#let label-of(written, item, lang) = {
  if lang == none or type(written) != str { return written }
  let bare = qualified(written).at(0)
  let i = languages.position(l => l == lang)
  if item == none or type(item) != dictionary or "n" not in item { return bare }
  let fallback = if is-code(bare) { name-in(item, lang) } else { bare }
  if "ln" not in item { return fallback }
  let target = item.ln.at(i)
  if target < 0 { return fallback }
  let key = fold(bare)
  let theirs = range(languages.len()).filter(j => item.ln.at(j) >= 0 and fold(item.n.at(item.ln.at(j))) == key)
  if is-code(bare) or (theirs.len() > 0 and i not in theirs) { item.n.at(target) } else { bare }
}

// The cities of a name, the likeliest first: in the country said after a comma; among those
// of the countries shown first, else a place of history lessons (h: Cordoue, Spain's, not
// Argentina's), else the most populated of that name
#let city-indices(name, shown) = {
  let (bare, code) = qualified(name)
  let key = fold(bare)
  let found = atlas.cities.enumerate().filter(((_, c)) => key in c.k and (code == none or c.c == code))
  let theirs = found.filter(((_, c)) => c.c in shown)
  (if theirs.len() > 0 { theirs } else { found }).sorted(key: ((_, c)) => (-c.at("h", default: 0), -c.p)).map(((i, _)) => i)
}
#let city-index(name, shown) = {
  let found = city-indices(name, shown)
  if found.len() == 0 { none } else { found.first() }
}
// A city's country as a name says it best: its two-letter code (ISO 3166-1), else its three
#let short-code(code) = {
  let two = atlas.countries.at(code, default: (k: ())).k.find(k => k.len() == 2 and k.match(regex("^[a-z]{2}$")) != none)
  if two == none { code } else { upper(two) }
}
// `among`: the map's countries ((code, frame) each: today's or a past year's); a city of that
// name in none of them and away from them (beyond their frame grown by half its size: not a
// neighbour's, London or Geneva beside France) refused, said, unless its country follows the
// name after a comma ("Brest, BY"): never a homonym afar taken for the one the map is about
#let find-city(name, shown, history: none, among: none) = {
  let i = city-index(name, shown)
  if i != none and among != none and among.len() > 0 and qualified(name).at(1) == none {
    let c = atlas.cities.at(i)
    let fs = among.map(((_, f)) => f)
    let (x0, y0) = (calc.min(..fs.map(f => f.at(0))), calc.min(..fs.map(f => f.at(1))))
    let (x1, y1) = (calc.max(..fs.map(f => f.at(2))), calc.max(..fs.map(f => f.at(3))))
    let (dx, dy) = ((x1 - x0) / 2 + atlas.scale, (y1 - y0) / 2 + atlas.scale)
    let near = c.x >= x0 - dx and c.x <= x1 + dx and c.y >= y0 - dy and c.y <= y1 + dy
    if not near and among.all(((code, _)) => code != c.c) {
      let there = atlas.countries.at(c.c, default: (n: (c.c,))).n.first()
      panic("no city called \"" + name + "\" in the map's countries (" + among.map(((code, _)) => code).join(", ") + ") in the atlas; it has one in " + there + ": \"" + qualified(name).at(0) + ", " + short-code(c.c) + "\" if that one is meant, else leave it out")
    }
  }
  if i == none {
    let said = what-is(name, "city", history: history)
    if said != none { panic("no city called \"" + name + "\" in the atlas: " + said) }
    panic("no city called \"" + name + "\" in the atlas (a country's capital, its regions' capitals, its largest cities, the places of history lessons): leave it out")
  }
  atlas.cities.at(i)
}

#let size(b) = (b.at(2) - b.at(0)) * (b.at(3) - b.at(1))
// The box around rings of points (x0, y0, x1, y1); none for no point
#let bounds(rings) = {
  let pts = rings.join(default: ())
  if pts.len() == 0 { return (0, 0, 0, 0) }
  (calc.min(..pts.map(q => q.at(0))), calc.min(..pts.map(q => q.at(1))),
   calc.max(..pts.map(q => q.at(0))), calc.max(..pts.map(q => q.at(1))))
}
// The frame's width (in degrees) from which a country is drawn with its coarse outline
#let COARSE = 120
#let touches(b, c) = b.at(2) >= c.at(0) and b.at(0) <= c.at(2) and b.at(3) >= c.at(1) and b.at(1) <= c.at(3)
// A shape's sides along the 180th meridian, in all its rings: their latitudes (lowest first)
#let on-meridian(x) = calc.abs(calc.abs(x) - 180 * atlas.scale) <= 0.01 * atlas.scale
#let meridian-sides(rings) = rings.map(points => (..points, points.first()).windows(2)
  .filter(((a, b)) => on-meridian(a.at(0)) and on-meridian(b.at(0)) and a.at(1) != b.at(1))
  .map(((a, b)) => (calc.min(a.at(1), b.at(1)), calc.max(a.at(1), b.at(1))))).join(default: ())
// A ring's side that is a seam: where Natural Earth cuts a shape along the 180th meridian, a
// side on it beside another of the same shape's (`cut`: its meridian-sides), the other half
// of the land (Chukotka's, Wrangel Island's) or the ring's own other edge (Antarctica's); or,
// on a map centred on a pole (`sign` its side), on the pole. Its outline drawn without them: a
// line down Chukotka at the meridian, from Antarctica's coast to the pole. A coast on the
// meridian with no land beyond it (Taveuni's, its east half too small for the atlas) is a
// coast; a side beyond the meridian (Chukotka's east, moved by 360° to Russia's side) too
#let seam-side(a, b, cut, sign: none) = {
  let side = (calc.min(a.at(1), b.at(1)), calc.max(a.at(1), b.at(1)))
  (on-meridian(a.at(0)) and on-meridian(b.at(0)) and side.at(0) < side.at(1)
    and cut.filter(((lo, hi)) => lo < side.at(1) and side.at(0) < hi).len() >= 2) or (
    sign != none and sign * a.at(1) >= 89.9 * atlas.scale and sign * b.at(1) >= 89.9 * atlas.scale)
}
// The moves round the world (0, +360°, −360° on a map crossed by routes) whose copy of a
// box `b` meets the frame: the others left out before any of its points is worked out
#let copies(b, spans, frame) = spans.filter(d => b == none or touches((b.at(0) + d, b.at(1), b.at(2) + d, b.at(3)), frame))

// A river, relief or water: of that name, those on the countries shown first (`near`, their
// box), the largest of them
// A water with the others of its name it touches (an ocean's north and south parts): one
// water, all its parts drawn; `parts` their indices
#let joined(items, found, top) = {
  let parts = found.filter(i => i == top or touches(items.at(i).b, items.at(top).b))
  if parts.len() == 1 { return (item: items.at(top), parts: parts) }
  let bs = parts.map(i => items.at(i).b)
  (item: items.at(top) + (
    r: parts.map(i => items.at(i).r).join(), at: parts.map(i => items.at(i).at).join(),
    b: (calc.min(..bs.map(b => b.at(0))), calc.min(..bs.map(b => b.at(1))),
        calc.max(..bs.map(b => b.at(2))), calc.max(..bs.map(b => b.at(3)))),
  ), parts: parts)
}
// How many letters one name differs from another by (Levenshtein's distance), at most `most`
// (more: none)
#let distance(a, b, most) = {
  let (a, b) = (a.clusters(), b.clusters())
  if calc.abs(a.len() - b.len()) > most { return none }
  let row = range(b.len() + 1)
  for (i, ca) in a.enumerate() {
    let next = (i + 1,)
    for (j, cb) in b.enumerate() {
      next.push(calc.min(row.at(j + 1) + 1, next.at(j) + 1, row.at(j) + if ca == cb { 0 } else { 1 }))
    }
    if calc.min(..next) > most { return none }
    row = next
  }
  if row.last() > most { none } else { row.last() }
}
// The words a name of a place shares with others of its kind ("détroit", "strait", "mer",
// "golfe", "de"): what is left is its own ("ormuz" of "détroit d'Ormuz")
#let common-words = ("detroit", "detroits", "strait", "straits", "channel", "passage", "pas", "canal", "canale",
  "canals", "kanal", "strasse", "stretto", "estrecho", "estreito", "golfe", "gulf", "golfo", "baie", "bay", "bahia",
  "bucht", "mer", "sea", "mar", "mare", "meer", "see", "ocean", "oceano", "lac", "lake", "lago", "fleuve", "river",
  "riviere", "rio", "fluss", "fiume", "mont", "monts", "mount", "mountains", "montagne", "montagnes", "massif",
  "monte", "montes", "monti", "gebirge", "desert", "deserto", "desierto", "wuste", "plaine", "plain", "ile", "iles",
  "island", "islands", "isla", "isola", "insel", "ilha", "peninsule", "peninsula", "of", "the", "de", "du", "des",
  "d", "la", "le", "les", "l", "di", "del", "della", "dei", "do", "da", "dos", "das", "von", "der", "die")
#let own-words(key) = key.split(" ").filter(w => w not in common-words).join(" ", default: "")
// The places the atlas has nearest a name it lacks, each by its name nearest it: a letter or
// two apart, or its own words a letter or two from theirs ("Hormuz", "Ormuz"); at most three,
// the nearest first
#let nearest-names(items, key) = {
  let own = own-words(key)
  let (whole, part) = (calc.max(1, calc.div-euclid(key.len(), 6)), calc.max(1, calc.div-euclid(own.len(), 4)))
  let found = ()
  for item in items {
    // (its keys, folded already: a name folded again only when it is kept; a key too long or
    // too short to be near never measured)
    let best = none
    for k in item.k {
      let d = if calc.abs(k.len() - key.len()) > whole { none } else { distance(key, k, whole) }
      if d == none and own.len() >= 4 and k.len() + part >= own.len() {
        let o = own-words(k)
        if o.len() > 0 and calc.abs(o.len() - own.len()) <= part { d = distance(own, o, part) }
      }
      if d != none and (best == none or d < best.at(0)) { best = (d, (k,)) } else if d != none and d == best.at(0) {
        best.at(1).push(k)
      }
    }
    if best != none {
      // the first of its names (the page's languages first) folded to one of the nearest
      // keys; else its first
      let name = item.n.find(n => fold(n) in best.at(1))
      let name = if name == none { item.n.first() } else { name }
      if found.all(((_, m)) => m != name) { found.push((best.at(0), name)) }
    }
  }
  found.sorted(key: ((d, _)) => d).slice(0, calc.min(3, found.len())).map(((_, n)) => n)
}
#let find-in(items, name, what, near, history: none) = {
  let key = fold(name)
  let found = items.filter(i => key in i.k)
  if found.len() == 0 {
    let said = what-is(name, what, history: history)
    if said != none { panic("no " + what + " called \"" + name + "\" in the atlas: " + said) }
    let close = nearest-names(items, key)
    if close.len() == 0 { panic("no " + what + " called \"" + name + "\" in the atlas: leave it out") }
    panic("no " + what + " called \"" + name + "\" in the atlas; it has " + close.map(n => "\"" + n + "\"").join(", ")
      + ": one of them when it is that place written otherwise, else leave it out")
  }
  let theirs = if near == none { () } else { found.filter(i => touches(i.b, near)) }
  let top = (if theirs.len() > 0 { theirs } else { found }).sorted(key: i => -size(i.b)).first()
  if what != "water" { return top }
  let all = range(items.len()).filter(i => key in items.at(i).k)
  joined(items, all, all.find(i => items.at(i) == top)).item
}

// Whether a point is within rings (an even number of their sides crossed on its left: out)
#let within-rings((x, y), rings) = rings.any(r => {
  let crossed = false
  for (i, (bx, by)) in r.enumerate() {
    let (ax, ay) = r.at(i - 1)
    if (ay > y) != (by > y) and x < ax + (bx - ax) * (y - ay) / (by - ay) { crossed = not crossed }
  }
  crossed
})
// A year's states on a country of today's land, the most of it first (Poland in 1942: the
// Reich's): its frame's points within it, each in the state it is in
#let states-on(code, all) = {
  let today = atlas.countries.at(code)
  let (x0, y0, x1, y1) = today.f
  let points = range(1, 8).map(i => range(1, 8).map(j => (x0 + (x1 - x0) * i / 8, y0 + (y1 - y0) * j / 8))).join()
    .filter(q => within-rings(q, today.r))
  let near = all.pairs().filter(((_, c)) => c.n.len() > 0 and touches(c.b, today.f))
  let counts = near.map(((k, c)) => (c.n.first(), points.filter(q => within-rings(q, c.r)).len())).filter(((_, n)) => n > 0)
  counts.sorted(key: ((_, n)) => -n).map(((name, _)) => name)
}

#let find-country(name, all: atlas.countries, year: none, history: none) = {
  let code = country-code(name, all: all)
  if code == none and year != none {
    // A country of today: the year's states on its land, said
    let today = country-code(name)
    if today != none and "t" not in atlas.countries.at(today) {
      let on = states-on(today, all)
      if on.len() > 0 {
        panic("no state called \"" + name + "\" in " + str(year) + " in the atlas: its land was then " + on.slice(0, calc.min(4, on.len())).map(n => "\"" + n + "\"").join(", ") + "; those, as they were named")
      }
    }
    // (the year's states sharing a word with it: the name to write, said)
    let words = fold(name).split(" ").filter(w => w.len() > 3)
    let near = all.values().filter(c => c.n.len() > 0 and words.any(w => c.k.any(k => w in k.split(" ")))).map(c => c.n.first())
    let hint = if near.len() > 0 { ": maybe " + near.slice(0, calc.min(5, near.len())).map(n => "\"" + n + "\"").join(", ") } else {
      ": its name then (\"Autriche-Hongrie\", \"URSS\", \"Afrique-Occidentale française\")"
    }
    panic("no state called \"" + name + "\" in " + str(year) + " in the atlas" + hint)
  }
  if code == none {
    let said = what-is(name, "country", history: history)
    if said != none { panic("no country called \"" + name + "\" in the atlas: " + said) }
    let close = nearest-names(all.values(), fold(name))
    if close.len() > 0 {
      panic("no country called \"" + name + "\" in the atlas; it has " + close.map(n => "\"" + n + "\"").join(", ") + ": one of them when it is that place written otherwise, else its usual name or its three-letter code (\"ESP\")")
    }
    panic("no country called \"" + name + "\" in the atlas: its usual name, or its three-letter code (\"ESP\")")
  }
  code
}

// A region of a country shown: its first-level divisions (a state, a département) or their
// groups (a région); `level` which of the two it is
#let region-of(name, shown) = {
  let key = fold(name)
  // (a loop, not a filter: a function naming `atlas`, made at each call, is hashed with it)
  for code in shown {
    if "t" in atlas.countries.at(code, default: (:)) { continue }
    let file = regions-file(code)
    for level in ("groups", "units") {
      for (i, r) in file.at(level).enumerate() {
        if key in r.k { return (code: code, level: level, index: i) }
      }
    }
  }
  none
}
#let find-region(name, shown, history: none) = {
  let found = region-of(name, shown)
  if found != none { return found }
  if shown.len() == 0 { panic("a region (\"" + name + "\") is shown with its country: put it in countries") }
  let said = what-is(name, "region", history: history)
  if said != none { panic("no region called \"" + name + "\" in the atlas for " + shown.join(", ") + ": " + said) }
  panic("no region called \"" + name + "\" in the atlas for " + shown.join(", ") + ": leave it out")
}

// The groups' colours, one each in their order: Okabe and Ito's, told apart by those who see
// colours differently, light enough for a name on them; the sky blue, nearest the sea's, last
#let palette = ("#e69f00", "#0072b2", "#009e73", "#cc79a7", "#d55e00", "#f0e442", "#56b4e9", "#a6761d").map(rgb)
// Their names, in its order: a group's, a zone's, a route's or a flow's `colour` (the lesson's
// own: the British Empire in pink), never another colour (a name always read on it, every
// colour told apart)
#let colour-names = ("orange", "blue", "green", "pink", "red", "yellow", "sky blue", "brown")

// A colour asked by its name (any case): its place in the palette; none when none asked;
// another refused, said
#let colour-of(c, what) = {
  if c == none { return none }
  let i = if type(c) == str { colour-names.position(n => n == lower(c.trim())) } else { none }
  if i == none {
    panic(what + "'s colour is one of the map's " + str(colour-names.len()) + ", " + colour-names.map(repr).join(", ") + ", not " + repr(c))
  }
  i
}

// The colours of marks drawn together (groups and zones; routes and kinds of flows), each
// `(asked, what, order)`: those asked theirs (one each: asked twice refused, said), then each
// other the first left in its order
#let colours-for(marks) = {
  let taken = (:)
  for (asked, what, _) in marks.filter(m => m.at(0) != none) {
    let k = str(asked)
    if k in taken {
      panic(taken.at(k) + " and " + what + " are both " + repr(colour-names.at(asked)) + ": one colour each, another for one of them")
    }
    taken.insert(k, what)
  }
  let out = ()
  for (asked, what, order) in marks {
    if asked == none {
      asked = order.find(j => str(j) not in taken)
      taken.insert(str(asked), what)
    }
    out.push(asked)
  }
  out
}
// In black and white (`print: "bw"`, a page printed in grey): each group's or zone's pattern in
// place of its colour, black on its background: lines at their own angle, a grid, crosses, dots
#let hatched(i, background: white) = {
  let s = 5pt
  let ink = (paint: black, thickness: 0.45pt)
  let marks = (
    () => place(line(start: (0pt, s), end: (s, 0pt), stroke: ink)),
    () => place(line(start: (0pt, s / 2), end: (s, s / 2), stroke: ink)),
    () => place(line(start: (s / 2, 0pt), end: (s / 2, s), stroke: ink)),
    () => place(line(start: (0pt, 0pt), end: (s, s), stroke: ink)),
    () => {
      place(line(start: (0pt, s / 2), end: (s, s / 2), stroke: ink))
      place(line(start: (s / 2, 0pt), end: (s / 2, s), stroke: ink))
    },
    () => place(dx: s / 2 - 0.7pt, dy: s / 2 - 0.7pt, circle(radius: 0.7pt, fill: black)),
    () => {
      place(line(start: (0pt, s), end: (s, 0pt), stroke: ink))
      place(line(start: (0pt, 0pt), end: (s, s), stroke: ink))
    },
    () => place(dx: s / 2 - 1pt, dy: s / 2 - 1pt, rect(width: 2pt, height: 2pt, fill: black)),
  )
  tiling(size: (s, s), {
    if background != none { place(rect(width: s, height: s, fill: background)) }
    marks.at(i)()
  })
}

// Groups as asked, checked: (name: its legend, countries: their codes, names: as written,
// regions: their names, colour: its place in the palette when asked); a past
// year's `empire`: a state and every land it ruled then (its colonies, protectorates)
#let read-groups(groups, all: atlas.countries, year: none, history: none) = {
  if type(groups) == dictionary { groups = (groups,) }  // a single group without its comma
  if groups.len() > palette.len() {
    panic("at most " + str(palette.len()) + " groups on a map, one colour each: join some")
  }
  let seen = (:)
  let out = ()
  for g in groups {
    if type(g) != dictionary or "legend" not in g {
      panic("a group is (legend: \"…\", countries: (…), regions: (…), colour: \"…\"): what the legend says of it, what it holds, its colour if the lesson says one")
    }
    for key in g.keys() {
      if key not in ("legend", "countries", "regions", "empire", "colour") {
        panic("a group holds a legend, countries, regions and a colour, not \"" + key + "\"")
      }
    }
    let g = g + (name: g.legend)
    let listed(key) = {
      let v = g.at(key, default: ())
      if type(v) == str { (v,) } else { v }
    }
    // (a part of the world: its countries, today's; each once)
    let wanted = listed("countries").map(n => {
      let part = if year == none and country-code(n, all: all) == none { area-codes(n) } else { none }
      if part == none { ((n, find-country(n, all: all, year: year, history: history)),) } else { part.map(c => (name-in(all.at(c), "en"), c)) }
    }).join(default: ())
    let wanted = wanted.enumerate().filter(((i, (_, c))) => wanted.slice(0, i).all(((_, d)) => d != c)).map(((_, w)) => w)
    let codes = wanted.map(((_, c)) => c)
    let names = wanted.map(((n, _)) => n)
    let ruled = ()  // (an empire's lands: never circled, too many small ones on a world map)
    if "empire" in g {
      if year == none { panic("an empire is a past year's (year: 1914): today's countries rule no colonies in the atlas") }
      let ruler = find-country(g.empire, all: all, year: year, history: history)
      let lands = all.pairs().filter(((_, c)) => c.at("o", default: none) == ruler).map(((code, _)) => code)
      for code in (ruler, ..lands).filter(c => c not in codes) {
        codes.push(code)
        names.push(all.at(code).n.first(default: code))  // (a land of no name: its code)
        if code != ruler { ruled.push(code) }
      }
    }
    if codes.len() + listed("regions").len() == 0 {
      panic("the group \"" + g.name + "\" holds no country nor region")
    }
    for (code, name) in codes.zip(names) {
      if code in seen {
        panic("\"" + name + "\" is in two groups (\"" + seen.at(code) + "\" and \"" + g.name + "\"): one group each")
      }
      seen.insert(code, g.name)
    }
    out.push((name: g.name, countries: codes, names: names, regions: listed("regions"), ruled: ruled,
      colour: colour-of(g.at("colour", default: none), "the group \"" + g.name + "\"")))
  }
  out
}

// Routes and flows: the places they pass found in the atlas, a sea route's way computed
// over the sea ways (ways.cbor, made by tools/atlas.py: nodes off the coasts and over the
// open sea, each joined to those it sees), never drawn by eye

// A difference of longitude the short way round (the Pacific crossed, not the world)
#let east(dx) = calc.rem-euclid(dx + 180 * atlas.scale, 360 * atlas.scale) - 180 * atlas.scale
// How far apart two points are, as ways.cbor measures it (a degree of longitude shortened
// by its latitude's cosine)
#let far(a, b) = {
  let dx = east(b.at(0) - a.at(0)) * calc.cos((a.at(1) + b.at(1)) / 2 / atlas.scale * 1deg)
  calc.sqrt(dx * dx + calc.pow(b.at(1) - a.at(1), 2))
}
// Beyond the polar circles the sea is ice: a route goes there only when it names a place there
#let polar = 66.5 * atlas.scale

// The shortest way over the sea from any of `sources` ((node, cost from the place)) to any
// of `targets` (node as a string: its cost to the place), toward `goal` (a point, or none):
// its nodes, or none when the sea joins them nowhere (A*, a heap of (estimate, cost, node))
#let sea-way(ways, sources, targets, goal, icy) = {
  let n = ways.p.len()
  let best = (none,) * n
  let prev = (none,) * n
  let guess(u) = if goal == none { 0 } else { far(ways.p.at(u), goal) * 0.95 }
  let heap = ()
  for (u, c) in sources {
    if best.at(u) == none or c < best.at(u) { best.at(u) = c }
  }
  for (u, c) in sources {
    if c == best.at(u) { heap.push((c + guess(u), c, u)) }
  }
  heap = heap.sorted(key: e => e.at(0))  // sorted, a heap already
  let found = none
  // (a for loop: Typst stops a while loop after ten thousand turns)
  for _ in range(ways.a.map(a => a.len()).sum() + sources.len()) {  // at most a turn per way in
    if heap.len() == 0 { break }
    let top = heap.first()
    if found != none and top.at(0) >= found.at(0) { break }
    let last = heap.pop()
    if heap.len() > 0 {
      heap.at(0) = last
      let i = 0
      let m = heap.len()
      while true {
        let (l, r) = (2 * i + 1, 2 * i + 2)
        let least = i
        if l < m and heap.at(l).at(0) < heap.at(least).at(0) { least = l }
        if r < m and heap.at(r).at(0) < heap.at(least).at(0) { least = r }
        if least == i { break }
        (heap.at(i), heap.at(least)) = (heap.at(least), heap.at(i))
        i = least
      }
    }
    let (_, g, u) = top
    if g > best.at(u) { continue }
    let key = str(u)
    if key in targets {
      let total = g + targets.at(key)
      if found == none or total < found.at(0) { found = (total, u) }
    }
    let next = ways.a.at(u)
    for j in range(0, next.len(), step: 2) {
      let v = next.at(j)
      let d = g + next.at(j + 1)
      if (best.at(v) == none or d < best.at(v)) and (icy or calc.abs(ways.p.at(v).at(1)) <= polar) {
        best.at(v) = d
        prev.at(v) = u
        heap.push((d + guess(v), d, v))
        let i = heap.len() - 1
        while i > 0 {
          let up = calc.div-euclid(i - 1, 2)
          if heap.at(up).at(0) <= heap.at(i).at(0) { break }
          (heap.at(i), heap.at(up)) = (heap.at(up), heap.at(i))
          i = up
        }
      }
    }
  }
  if found == none { return none }
  let u = found.at(1)
  let way = (u,)
  while prev.at(u) != none and way.len() <= n {
    u = prev.at(u)
    way.push(u)
  }
  way.rev()
}

// A place a route or a flow passes, by any of its names: a city (those of the countries
// shown first), a cape, a canal, a sea or strait, a country, a part of the world (a
// continent, an island, a peninsula, a coast); none when the atlas has none. With a country
// after a comma, a city, cape or part of the world in it, else that country (the place the
// atlas lacks there: said, its country offered instead, never guessed). A city's `others`:
// the other cities of its name
#let city-place(i, name, ways, others) = {
  let c = atlas.cities.at(i)
  (kind: "city", name: name, xy: (c.x, c.y), port: ways.cities.at(i), nodes: (), city: c, index: i, others: others, item: c)
}
// A past state's nodes off its coast, read back (tools/atlas.py's with_ways: the first, then
// each one's difference to the one before)
#let coast-nodes(steps) = {
  let (out, u) = ((), 0)
  for d in steps {
    u += d
    out.push(u)
  }
  out
}
#let country-place(code, name, ways, all: none) = {
  if all != none and code not in ways.countries {
    // A past year's state: from its inmost point, by land; by sea, from the nodes off its
    // coast (its layer's, as a country's: none, a state with no coast, or a layer made before)
    let c = all.at(code)
    return (kind: "country", name: name, code: code, xy: c.at, port: c.at("p", default: none), nodes: coast-nodes(c.at("s", default: ())), rings: c.r, f: c.f, item: c)
  }
  let place = ways.countries.at(code)
  let c = atlas.countries.at(code)
  // (an island in the open sea: a port off its coast, as a city's, the way going to it)
  (kind: "country", name: name, code: code, xy: place.at, port: place.at("p", default: none), nodes: place.s, rings: c.r, f: c.f, item: c)
}
#let relief-place(i, name, ways, reliefs-all) = {
  let r = reliefs-all.at(i)
  (kind: "relief", name: name, xy: r.at.first(), port: none, nodes: ways.reliefs.at(i), rings: r.r, spots: r.at, item: r)
}
#let find-place(name, shown, ways, waters-all, reliefs-all, all: none, history: none) = {
  let (bare, code) = qualified(name)
  let cities = city-indices(name, shown)
  if cities.len() > 0 { return city-place(cities.first(), bare, ways, cities.slice(1)) }
  let key = fold(bare)
  if code != none {
    // In the country said: a cape or a part of the world on it
    let b = atlas.countries.at(code).b
    let within((x, y)) = x >= b.at(0) and x <= b.at(2) and y >= b.at(1) and y <= b.at(3)
    for c in ways.capes {
      if key in c.k and within((c.x, c.y)) { return (kind: "cape", name: bare, xy: (c.x, c.y), port: c.s, nodes: (), item: c) }
    }
    let found = reliefs-all.enumerate().filter(((_, r)) => key in r.k and touches(r.b, b))
    if found.len() > 0 { return relief-place(found.sorted(key: ((_, r)) => -size(r.b)).first().at(0), bare, ways, reliefs-all) }
    let country = name.split(",").last().trim()
    panic("no place called \"" + bare + "\" in " + country + " in the atlas: name the country (\"" + country + "\") or another place the route or flow passes, or leave it out")
  }
  for c in ways.capes {
    if key in c.k { return (kind: "cape", name: name, xy: (c.x, c.y), port: c.s, nodes: (), item: c) }
  }
  for c in ways.canals {
    if key in c.k {
      let ((ax, ay), (bx, by)) = c.xy
      return (kind: "canal", name: name, xy: ((ax + bx) / 2, (ay + by) / 2), ends: c.ends, ends-xy: c.xy, port: none, nodes: (), item: c)
    }
  }
  let found = range(waters-all.len()).filter(i => key in waters-all.at(i).k and not waters-all.at(i).lake)
  if found.len() > 0 {
    let top = found.sorted(key: i => -size(waters-all.at(i).b)).first()
    let (item, parts) = joined(waters-all, found, top)
    // (an ocean's parts: its ways in all of them)
    return (kind: "water", name: name, xy: item.at.first(), port: none, nodes: parts.map(i => ways.waters.at(i)).join(), rings: item.r, spots: item.at, item: item)
  }
  for (code, c) in (if all == none { atlas.countries } else { all }) {
    if key in c.k { return country-place(code, name, ways, all: all) }
  }
  let found = reliefs-all.enumerate().filter(((_, r)) => key in r.k)
  if found.len() > 0 {
    return relief-place(found.sorted(key: ((_, r)) => -size(r.b)).first().at(0), name, ways, reliefs-all)
  }
  none
}

#let place-or-said(name, shown, ways, waters-all, reliefs-all, all: none, history: none) = {
  if type(name) != str { panic("a place is its name, a string: \"" + repr(name) + "\" is not") }
  let place = find-place(name, shown, ways, waters-all, reliefs-all, all: all, history: history)
  if place == none {
    let said = what-is(name, "place", history: history)
    if said != none and said.contains("region of") { panic("no place called \"" + name + "\" in the atlas: " + said.replace(": that country in countries, it in regions", ": that country instead")) }
    panic("no place called \"" + name + "\" in the atlas (a city, a cape, a canal, a sea or strait, a country, a continent or a part of one): name another the route or flow passes, or leave it out")
  }
  place
}

// Every place of routes or flows the atlas lacks, said at once (the AI's next try fixes them
// all, not one a try)
#let all-said(names, shown, ways, waters-all, reliefs-all, all: none, history: none) = {
  let missing = names.filter(n => type(n) == str and not n.contains(",")).dedup()
    .filter(n => (all != none or area-codes(n) == none) and find-place(n, shown, ways, waters-all, reliefs-all, all: all, history: history) == none)
  if missing.len() > 1 {
    panic("no places called " + missing.map(n => "\"" + n + "\"").join(", ") + " in the atlas (a city, a cape, a canal, a sea or strait, a country, a continent or a part of one): name others the routes or flows pass, or leave them out")
  }
}

// Points drawn one after the other: each on the side of the 180th meridian nearest the one
// before (a way across the Pacific in one piece)
#let unwrapped(points) = {
  let out = ()
  for (x, y) in points {
    if out.len() > 0 { x = out.last().at(0) + east(x - out.last().at(0)) }
    if out.len() == 0 or out.last() != (x, y) { out.push((x, y)) }
  }
  out
}

// The longitudes boxes span on the world's circle: from the end of the widest gap between
// them round to its start (across the 180th meridian when the gap is elsewhere)
#let spread(boxes) = {
  let full = 360 * atlas.scale
  let spans = boxes.map(b => {
    let turns = calc.floor((b.at(0) + full / 2) / full)
    (b.at(0) - turns * full, b.at(2) - turns * full)
  }).sorted(key: b => b.at(0))
  let merged = ()
  for (a, b) in spans {
    if merged.len() > 0 and a <= merged.last().at(1) {
      merged.last() = (merged.last().at(0), calc.max(merged.last().at(1), b))
    } else { merged.push((a, b)) }
  }
  // The gap before each span (the first's: from the last's end round to it)
  let gaps = merged.enumerate().map(((i, (a, _))) => if i == 0 { a + full - merged.last().at(1) } else { a - merged.at(i - 1).at(1) })
  let widest = range(merged.len()).sorted(key: i => -gaps.at(i)).first()
  if gaps.at(widest) <= 0 { return (-full / 2, full / 2) }  // all the world
  (merged.at(widest).at(0), merged.at(widest - 1).at(1) + if widest == 0 { 0 } else { full })
}

// Routes as asked, checked, their ways found: (name: its legend, by, stops: the places, way: its
// points)
#let read-routes(routes, shown, ways, waters-all, reliefs-all, all: none, history: none) = {
  if type(routes) == dictionary { routes = (routes,) }
  let names = routes.filter(r => type(r) == dictionary).map(r => r.at("places", default: ())).map(p => if type(p) == str { (p,) } else { p })
  all-said(names.join(default: ()), shown, ways, waters-all, reliefs-all, all: all, history: history)
  routes.map(r => {
    if type(r) != dictionary or "legend" not in r or "places" not in r {
      panic("a route is (legend: \"…\", places: (…), by: \"sea\" or \"land\", colour: \"…\"): what the legend says of it, the places it passes in their order, its colour if the lesson says one")
    }
    for key in r.keys() {
      if key not in ("legend", "places", "by", "colour") { panic("a route holds a legend, places, by and a colour, not \"" + key + "\"") }
    }
    let r = r + (name: r.legend)
    let colour = colour-of(r.at("colour", default: none), "the route \"" + r.legend + "\"")
    let by = r.at("by", default: "sea")
    if by not in ("sea", "land") { panic("a route goes by \"sea\" or by \"land\", not \"" + str(by) + "\"") }
    let names = if type(r.places) == str { (r.places,) } else { r.places }
    if names.len() < 2 {
      panic("the route \"" + r.name + "\" passes fewer than two places: its start and its end at least, in their order")
    }
    let stops = names.map(n => place-or-said(n, shown, ways, waters-all, reliefs-all, all: all, history: history))
    // A city whose name others share: the one nearest the places before and after it on the
    // route (Tripoli after Beirut, Lebanon's; after Tunis, Libya's)
    stops = stops.enumerate().map(((i, p)) => {
      if p.kind != "city" or p.others.len() == 0 { return p }
      let near = stops.enumerate().filter(((j, _)) => j == i - 1 or j == i + 1).map(((_, q)) => q.xy)
      let best = (p.index,) + p.others
      let best = best.sorted(key: j => near.map(q => far((atlas.cities.at(j).x, atlas.cities.at(j).y), q)).sum()).first()
      if best == p.index { p } else { city-place(best, p.name, ways, ()) }
    })
    if by == "land" { return (name: r.name, by: by, stops: stops, way: unwrapped(stops.map(p => p.xy)), at: stops.map(p => p.xy), colour: colour) }
    // By sea: each place's way in and out (a port and the nodes it sees, or the nodes off a
    // coast, in a sea), the shortest way from one to the next
    let icy = stops.any(p => calc.abs(p.xy.at(1)) > polar)
    for p in stops {
      if p.kind == "water" and p.nodes.len() == 0 {
        panic("no way by sea to \"" + p.name + "\": a sea apart from the oceans (a lake, an inland sea)")
      }
      if p.kind != "canal" and p.port == none and p.nodes.len() == 0 {
        panic("\"" + p.name + "\" is not by the sea: a sea route passes ports, capes, canals, seas and straits, countries or islands by the sea")
      }
    }
    let node-xy(u) = (ways.p.at(u).at(0), ways.p.at(u).at(1))
    let port-ways(port) = {
      let at = (port.at(0), port.at(1))
      port.slice(2).map(u => (u, far(at, node-xy(u))))
    }
    // A port at a canal's mouth (Suez, Colón): the canal open from it, its other mouth a way
    // in and out too
    let mouth(p) = if p.kind != "city" { none } else {
      let found = ways.canals.find(c => c.xy.contains(p.xy))
      if found == none { none } else {
        let j = found.xy.position(e => e == p.xy)
        (other: found.ends.at(1 - j), xy: (found.xy.at(j), found.xy.at(1 - j)))
      }
    }
    let way = ()
    let at = ()  // where the way meets each place
    let from = none  // the nodes the next leg leaves from, with their cost
    let beyond = none  // the canal the last place opens: its other mouth, the leg's own nodes
    for (i, p) in stops.enumerate() {
      let ends = if p.kind == "canal" { p.ends } else if p.port != none { (p.port,) } else { none }
      let m = mouth(p)
      if i > 0 {
        let targets = (:)
        if ends != none {
          for port in ends {
            for (u, c) in port-ways(port) { targets.insert(str(u), c) }
          }
        } else {
          for u in p.nodes { targets.insert(str(u), 0) }
        }
        if m != none {
          for (u, c) in port-ways(m.other) {
            if str(u) not in targets { targets.insert(str(u), c) }
          }
        }
        let goal = if m == none and ends != none and ends.len() == 1 { (ends.first().at(0), ends.first().at(1)) } else { none }
        let nodes = sea-way(ways, from, targets, goal, icy)
        if nodes == none {
          panic("no way by sea from \"" + stops.at(i - 1).name + "\" to \"" + p.name + "\": they are on seas the sea doesn't join")
        }
        // Left by the canal the place before opens: through it first
        if beyond != none and beyond.other.slice(2).contains(nodes.first()) and not beyond.own.contains(nodes.first()) {
          way += (beyond.xy.at(0), beyond.xy.at(1), (beyond.other.at(0), beyond.other.at(1)))
        }
        beyond = none
        way += nodes.map(node-xy)
        if ends == none {
          at.push(node-xy(nodes.last()))
          from = ((nodes.last(), 0),)
          continue
        }
        // Come to the canal's other mouth: through it to the place
        if m != none and m.other.slice(2).contains(nodes.last()) and not ends.first().slice(2).contains(nodes.last()) {
          way.push((m.other.at(0), m.other.at(1)))
          way += (m.xy.at(1), m.xy.at(0))
        }
        if p.kind == "canal" {
          // The end it came to (the nearest), then through the canal to the other
          let reached = ends.enumerate().find(((_, port)) => port.slice(2).contains(nodes.last())).at(0)
          let (into, out) = (ends.at(reached), ends.at(1 - reached))
          way.push((into.at(0), into.at(1)))
          way += (p.ends-xy.at(reached), p.ends-xy.at(1 - reached)).map(((x, y)) => (x, y))
          way.push((out.at(0), out.at(1)))
          at.push(p.xy)
          from = port-ways(out)
          continue
        }
      }
      // A port: in from the sea to the place, out again
      if ends != none {
        let port = ends.first()
        if i > 0 { way.push((port.at(0), port.at(1))) }
        if p.kind == "city" { way.push(p.xy) }
        at.push(if p.kind in ("city", "cape") { p.xy } else { (port.at(0), port.at(1)) })
        if i < stops.len() - 1 {
          way.push((port.at(0), port.at(1)))
          from = port-ways(port)
          if m != none {
            from += port-ways(m.other)
            beyond = (other: m.other, own: port.slice(2), xy: m.xy)
          }
        }
      } else {
        // a first place that is a coast or a sea: the leg leaves from the nearest of its nodes
        from = p.nodes.map(u => (u, 0))
        at.push(none)
      }
    }
    // A first place met where its leg left it (a country's coast, a sea)
    if at.first() == none { at.at(0) = way.first() }
    (name: r.name, by: by, stops: stops, way: unwrapped(way), at: at, colour: colour)
  })
}

// A flow's end as asked: a place, several, or several and the region they make, (places: (…),
// name: "…"): (names, name)
#let flow-end(end) = {
  if type(end) == str { return ((end,), none) }
  if type(end) == dictionary {
    for key in end.keys() {
      if key not in ("places", "name") { panic("a flow's end is a place, several, or (places: (…), name: \"…\"): the region they make, written on the map; not \"" + key + "\"") }
    }
    let places = end.at("places", default: ())
    return (if type(places) == str { (places,) } else { places }, end.at("name", default: none))
  }
  (end, none)
}
// Flows as asked, checked: (from, to: each its places, its middle `xy`, the point the arrow
// leaves or reaches `at`, its name when several places make it; kind: its legend, value, label)
#let read-flows(flows, shown, ways, waters-all, reliefs-all, all: none, history: none) = {
  if type(flows) == dictionary { flows = (flows,) }
  let ends = flows.filter(f => type(f) == dictionary).map(f => (f.at("from", default: ()), f.at("to", default: ())))
  all-said(ends.join(default: ()).map(e => flow-end(e).at(0)).join(default: ()), shown, ways, waters-all, reliefs-all, all: all, history: history)
  flows.map(f => {
    if type(f) != dictionary or "from" not in f or "to" not in f {
      panic("a flow is (from: …, to: …, legend: \"…\", value: …, label: \"…\", colour: \"…\"): where it leaves and where it goes, a place or several, what the legend says of its kind (one colour each), its size, what is written on it, its kind's colour if the lesson says one")
    }
    for key in f.keys() {
      if key not in ("from", "to", "legend", "value", "label", "colour") {
        panic("a flow holds from, to, legend, value, label and a colour, not \"" + key + "\"")
      }
    }
    let value = f.at("value", default: none)
    if value != none and type(value) not in (int, float) {
      panic("a flow's value is a number (its size, the arrow's width), not \"" + repr(value) + "\"")
    }
    let side(end) = {
      let (names, name) = flow-end(f.at(end))
      if names.len() == 0 { panic("a flow leaves from a place and goes to a place: none given") }
      // A part of the world the atlas has no place for (East Asia, Latin America): its
      // countries, the region they make named as it was
      let part = if all == none and names.len() == 1 and type(names.first()) == str and area-codes(names.first()) != none and find-place(names.first(), shown, ways, waters-all, reliefs-all, history: history) == none { area-codes(names.first()) } else { none }
      if part != none {
        if name == none { name = names.first() }
        names = part.map(c => name-in(atlas.countries.at(c), "en"))
      }
      if names.len() > 1 and name == none {
        panic("a flow's " + end + " is several places (" + names.map(repr).join(", ") + "): name the region they make, " + end + ": (places: (…), name: \"…\"), written on the map")
      }
      // Several places making a region: a name that is a country's too is the country (Kuwait,
      // Singapore), not its city
      let places = names.map(n => {
        let code = if names.len() > 1 { country-code(n, all: if all == none { atlas.countries } else { all }) } else { none }
        if code != none { country-place(code, n, ways, all: all) } else { place-or-said(n, shown, ways, waters-all, reliefs-all, all: all, history: history) }
      })
      // Several: their middle, each on the side of the first
      let points = unwrapped(places.map(p => p.xy))
      let xy = (points.map(p => p.at(0)).sum() / points.len(), points.map(p => p.at(1)).sum() / points.len())
      (places: places, xy: xy, name: if places.len() > 1 { name } else { none })
    }
    let (from, to) = (side("from"), side("to"))
    // A region's arrow leaves from (reaches) its place nearest the other end: Mexico's for
    // Latin America toward the United States, the arrow from the region's edge; a continent's
    // or a sea's, its spot nearest (Europe toward West Africa: its south-west, not the middle
    // of Russia its name is written on)
    let nearest(s, other) = s.places.map(p => p.at("spots", default: (p.xy,))).join().sorted(key: q => far(q, other)).first()
    let from-at = nearest(from, to.xy)
    let to-at = nearest(to, from-at)
    let from-at = nearest(from, to-at)
    (from: from + (at: from-at), to: to + (at: to-at),
     kind: f.at("legend", default: none), value: value, label: f.at("label", default: none),
     colour: colour-of(f.at("colour", default: none), "a flow of \"" + str(f.at("legend", default: "no legend")) + "\""))
  })
}

// A country's rings without its copies of its far parts (their boxes): those within one of
// them, a tenth of a degree around (France's La Réunion within La Réunion's)
#let without-copies(rings, boxes) = rings.filter(points => not boxes.any(((x0, y0, x1, y1)) =>
  points.all(((x, y)) => x >= x0 - 10 and x <= x1 + 10 and y >= y0 - 10 and y <= y1 + 10)))

// A point within a ring (even-odd: a ray to its east crossing its sides an odd number of times)
#let on-land(ring, (x, y)) = {
  let inside = false
  for (i, b) in ring.enumerate() {
    let a = ring.at(i - 1)
    if (a.at(1) > y) != (b.at(1) > y) and x < a.at(0) + (y - a.at(1)) * (b.at(0) - a.at(0)) / (b.at(1) - a.at(1)) {
      inside = not inside
    }
  }
  inside
}

// A round number for a legend: 1, 2 or 5 times a power of ten, the largest not above v
#let round-below(v) = {
  let e = calc.floor(calc.log(v))
  let p = calc.pow(10.0, e)
  let n = (5, 2, 1).find(m => m * p <= v)
  let r = (if n == none { 1 } else { n }) * p
  // (rounded to its own digits: 0.000005, never 4.9999999999999996e-6)
  if r >= 1 { int(calc.round(r)) } else { calc.round(r, digits: -e) }
}
// The languages whose numbers take a decimal comma (CLDR's decimal symbol, by language; a
// region writing a point, Mexico's Spanish, Switzerland's German, not told apart): the
// legend's numbers written so in a document of that language (text.lang)
#let comma-languages = ("af", "az", "be", "bg", "bs", "ca", "cs", "da", "de", "el", "es", "et", "eu", "fi", "fo",
  "fr", "gl", "hr", "hu", "hy", "id", "is", "it", "ka", "kk", "ky", "lb", "lt", "lv", "mk", "mn", "nb", "nl", "nn",
  "no", "pl", "pt", "ro", "ru", "sk", "sl", "sq", "sr", "sv", "tr", "uk", "uz", "vi")

// The outline of a few points spread on the page (a zone a few cities span: a megalopolis),
// rounded `r` around them: their convex hull, each corner an arc (one point: a circle; two:
// a band with round ends)
#let rounded-hull(points, r) = {
  let pts = points.dedup()
  // (Andrew's monotone chain)
  let cross(o, a, b) = ((a.at(0) - o.at(0)) / 1pt * (b.at(1) - o.at(1)) / 1pt - (a.at(1) - o.at(1)) / 1pt * (b.at(0) - o.at(0)) / 1pt)
  let sorted = pts.sorted(key: q => (q.at(0) / 1pt, q.at(1) / 1pt))
  let half(seq) = {
    let out = ()
    for q in seq {
      while out.len() >= 2 and cross(out.at(-2), out.at(-1), q) <= 0 { let _ = out.pop() }
      out.push(q)
    }
    out
  }
  let hull = if sorted.len() <= 1 { sorted } else {
    let (lower, upper) = (half(sorted), half(sorted.rev()))
    lower.slice(0, -1) + upper.slice(0, -1)
  }
  if hull.len() == 0 { return () }
  let n = hull.len()
  let (mx, my) = (hull.map(q => q.at(0)).sum() / n, hull.map(q => q.at(1)).sum() / n)
  // An edge's normal, away from the middle
  let normal(a, b) = {
    let (dx, dy) = ((b.at(0) - a.at(0)) / 1pt, (b.at(1) - a.at(1)) / 1pt)
    let l = calc.sqrt(dx * dx + dy * dy)
    let (nx, ny) = if l == 0 { (1.0, 0.0) } else { (dy / l, -dx / l) }
    let (ex, ey) = (((a.at(0) + b.at(0)) / 2 - mx) / 1pt, ((a.at(1) + b.at(1)) / 2 - my) / 1pt)
    if nx * ex + ny * ey < 0 { (-nx, -ny) } else { (nx, ny) }
  }
  let arc(v, from, sweep) = {
    let steps = calc.max(2, calc.ceil(calc.abs(sweep) / 15deg))
    range(steps + 1).map(j => {
      let a = from + sweep * j / steps
      (v.at(0) + r * calc.cos(a), v.at(1) + r * calc.sin(a))
    })
  }
  if n == 1 { return arc(hull.first(), 0deg, 360deg).slice(0, -1) }
  if n == 2 {
    // each end a half circle away from the other
    let (a, b) = (hull.first(), hull.last())
    let side(v, u) = {
      let out = calc.atan2((v.at(0) - u.at(0)) / 1pt, (v.at(1) - u.at(1)) / 1pt)
      arc(v, out - 90deg, 180deg)
    }
    return side(b, a) + side(a, b)
  }
  let out = ()
  for i in range(n) {
    let v = hull.at(i)
    let a1 = calc.atan2(..normal(hull.at(i - 1), v))
    let a2 = calc.atan2(..normal(v, hull.at(calc.rem(i + 1, n))))
    // the short way from one to the other (a convex corner turns less than half a turn)
    let d = a2 - a1
    let d = d - calc.round(d / 360deg) * 360deg
    out += arc(v, a1, d)
  }
  out
}

// The map's own icons (`icon-set: auto`): Maki's (Mapbox, CC0 1.0; tools/icons.py), each by the
// English words a lesson names it by ("harbor", "port"); `map-icons.words` lists them all
#let map-icons = json("icons.json")
// An icon of the map's own, by a word naming it (any case; hyphens as spaces): one colour on a
// white halo (seen on any map's colours), `size` square; a word naming none refused, said
#let atlas-icon(word, size: 10pt) = {
  let key = if type(word) == str { fold(word) } else { none }
  let name = map-icons.words.at(key, default: none)
  if name == none {
    let known = map-icons.words.keys().sorted().map(w => "\"" + w + "\"").join(", ")
    panic("no icon called " + repr(word) + " among the map's " + str(map-icons.icons.len()) + " (Maki's), named " + known + "; or icon-set: a function of your own")
  }
  let d = map-icons.icons.at(name)
  let halo = "<path d='" + d + "' fill='#ffffff' stroke='#ffffff' stroke-width='2.4' stroke-linejoin='round'/>"
  let svg = "<svg xmlns='http://www.w3.org/2000/svg' viewBox='-1.5 -1.5 18 18'>" + halo + "<path d='" + d + "' fill='#262626'/></svg>"
  image(bytes(svg), format: "svg", width: size, height: size)
}

// The atlas's populations of cities, by their names (as `cities` takes them: "Tripoli, Libya"
// for one of several), for `circles`' values: each its urban area's, in millions, rounded to a tenth
// (0.1 at least). Natural Earth's POP_MAX (populated places, 5.1.2): for the some 500 largest
// urban areas, the UN's World Urbanization Prospects (2007 revision) estimate as Natural Earth
// took it in 2010; for the others, LandScan's of the same years. Circa 2010, then: write
// another source's numbers when the map needs today's.
#let population(..names) = {
  if names.named().len() > 0 { panic("population takes cities' names: population(\"Tokyo\", \"Delhi\")") }
  names.pos().map(name => {
    if type(name) != str { panic("population takes cities' names, not " + repr(name)) }
    // (a name cities of several countries share: population() knows no map's countries, so
    // it never picks one; "Name, CC" names the one meant, and the map draws that one, the
    // same city whose number it is)
    let (bare, code) = qualified(name)
    if code == none {
      let key = fold(bare)
      let homes = atlas.cities.filter(c => key in c.k).map(c => c.c).dedup()
      if homes.len() > 1 {
        panic("several cities called \"" + name + "\" in the atlas: population needs the one meant, " + homes.map(h => "\"" + bare + ", " + short-code(h) + "\"").join(" or ") + " (written so in circles' values, the map draws that one)")
      }
    }
    let c = find-city(name, ())
    (name, calc.max(0.1, calc.round(c.p / 1000000, digits: 1)))
  }).to-dict()
}

// countries: shown white and framed (names or codes); cities: a red dot each; regions: of
// the countries shown, coloured, their country's others outlined; rivers: blue lines;
// reliefs (mountains, deserts, plains, peninsulas, islands) and waters (oceans, seas, gulfs,
// straits, canals, lakes): coloured, a ring when too small to see; groups: countries or regions (of a country shown or grouped) coloured by
// group, one colour each, a legend under the map, all framed; routes: (name, places, by: "sea"
// or "land"), each its way in its colour with arrows; flows: (from, to, kind, value, label),
// a curved arrow each, its kind's colour, as wide as its value; routes and flows in the
// legend, framed; each named when labels; width, height: the most the map takes
// The parallels a map can draw (parallels: true): the equator, the tropics and the polar
// circles, their latitude (the tropics' and circles' as the Earth's tilt puts them, 23.44°) and
// their names in the page's languages
#let PARALLELS = (
  (at: 0, names: (fr: "Équateur", en: "Equator", de: "Äquator", es: "Ecuador", it: "Equatore", pt: "Equador")),
  (at: 23.44, names: (fr: "Tropique du Cancer", en: "Tropic of Cancer", de: "Wendekreis des Krebses",
    es: "Trópico de Cáncer", it: "Tropico del Cancro", pt: "Trópico de Câncer")),
  (at: -23.44, names: (fr: "Tropique du Capricorne", en: "Tropic of Capricorn", de: "Wendekreis des Steinbocks",
    es: "Trópico de Capricornio", it: "Tropico del Capricorno", pt: "Trópico de Capricórnio")),
  (at: 66.56, names: (fr: "Cercle polaire arctique", en: "Arctic Circle", de: "Nördlicher Polarkreis",
    es: "Círculo polar ártico", it: "Circolo polare artico", pt: "Círculo Polar Ártico")),
  (at: -66.56, names: (fr: "Cercle polaire antarctique", en: "Antarctic Circle", de: "Südlicher Polarkreis",
    es: "Círculo polar antártico", it: "Circolo polare antartico", pt: "Círculo Polar Antártico")),
)
// A degree of latitude in kilometres (the Earth's mean, a meridian's degree)
#let KM-PER-DEGREE = 111.2

// A locator map: where a map lies, the world or its part around the map's frame (`frame`: its
// box in the atlas's units, as the map cut it), today's land grey, the frame's rectangle in
// red (a dot when too small to see), `width` wide. Its extent: six times the frame's, 40° of
// longitude at least, the frame in its middle; the world beyond 120° (a continent's map)
#let LOCATOR-RED = rgb("#d62f2f")
#let locator-map(frame, width) = {
  let s = atlas.scale
  let (x0, y0, x1, y1) = frame
  let (cx, cy) = ((x0 + x1) / 2, (y0 + y1) / 2)
  // (its own projection: equirectangular around its middle latitude, as a map's; the world's
  // plain, its poles' empty bands left out)
  let world = (x1 - x0) * 6 >= 120 * s
  let (l, b, r, t, k) = if world { (-180 * s, -58 * s, 180 * s, 84 * s, 1) } else {
    let k = calc.cos(cy / s * 1deg)
    let w = calc.max((x1 - x0) * 6, 40 * s)
    let h = calc.max((y1 - y0) * 6, w * k * 0.7)
    let (b, t) = (calc.max(cy - h / 2, -85 * s), calc.min(cy + h / 2, 85 * s))
    (cx - w / 2, b, cx + w / 2, t, k)
  }
  let unit = width / ((r - l) * k)
  let height = (t - b) * unit
  let at((x, y)) = ((x - l) * k * unit, (t - y) * unit)
  box(width: width, height: height, clip: true, fill: rgb("#dbe9f6"), stroke: 0.6pt + luma(90), {
    let outlines = unpacked-outlines(cbor("coarse.cbor"))
    for (code, c) in atlas.countries.pairs().filter(((_, c)) => "t" not in c and touches(c.b, (l, b, r, t))) {
      for ring in outlines.at(code, default: c.r) {
        // (a point less than half a point from the last kept skipped: a locator is small)
        let kept = ()
        for q in ring {
          let (x, y) = at(q)
          if kept.len() == 0 or calc.abs((x - kept.last().at(0)) / 1pt) + calc.abs((y - kept.last().at(1)) / 1pt) >= 0.5 {
            kept.push((x, y))
          }
        }
        if kept.len() >= 3 { place(polygon(fill: luma(200), stroke: none, ..kept)) }
      }
    }
    let (a, z) = (at((x0, y1)), at((x1, y0)))
    if z.at(0) - a.at(0) < 4pt and z.at(1) - a.at(1) < 4pt {
      let (mx, my) = ((a.at(0) + z.at(0)) / 2, (a.at(1) + z.at(1)) / 2)
      place(dx: mx - 2pt, dy: my - 2pt, circle(radius: 2pt, fill: LOCATOR-RED, stroke: 0.5pt + white))
    } else {
      place(dx: a.at(0), dy: a.at(1), rect(width: z.at(0) - a.at(0), height: z.at(1) - a.at(1),
        stroke: 1pt + LOCATOR-RED))
    }
  })
}

// Points as drawn on the page (lengths), one a cell (`step` points square) for each run of
// points in it: a small scale draws no more than the eye sees. Of a run, its point nearest the
// cell's top left (the least x, then y): the one a neighbour keeps too, whichever way its ring
// goes, their common border drawn on the same points (thinned from the last point kept, each
// kept others: the border drawn twice a little apart, as if gone over again)
#let thin(points, step) = {
  let kept = ()
  let cell = none
  for (x, y) in points {
    let here = (calc.floor(x / 1pt / step), calc.floor(y / 1pt / step))
    if here != cell {
      kept.push((x, y))
      cell = here
    } else if (x / 1pt, y / 1pt) < (kept.last().at(0) / 1pt, kept.last().at(1) / 1pt) {
      kept.last() = (x, y)
    }
  }
  kept
}

// A name on the map with a halo: its letters first in white, thick, then in their own colour over
// them, legible over a line, a border or a coast without the pale box that lightened a region's
// colour around it (Normandy's orange under its name)
// (its box kept, filled with nothing to see: the place a name takes, as the map placed it)
#let haloed(body) = box(fill: white.transparentize(100%), {
  place(top, { set text(stroke: (paint: white, thickness: 1pt, join: "round", cap: "round")); body })
  body
})

// The atlas's unit, and the atlas by a function, for one-map's stages: a function naming `atlas`
// carries the whole atlas with it, hashed once a function (a few more a compilation); these
// two carry it for them all
#let atlas-scale = atlas.scale
#let atlas-of() = atlas

// A point by its latitude and longitude in degrees (north and east positive), as the atlas
// keeps its places; `what` the thing it is a point of, in a refusal
#let geo(q, what) = {
  if type(q) != array or q.len() != 2 or q.any(v => type(v) not in (int, float)) {
    panic(what + ": a point is (latitude, longitude) in degrees, north and east positive, (40.4, 116.6), not " + repr(q))
  }
  let (la, lo) = q
  if la < -90 or la > 90 or lo < -180 or lo > 180 {
    panic(what + ": a latitude is between -90 and 90 and a longitude between -180 and 180, not " + repr(q))
  }
  (lo * atlas-scale, la * atlas-scale)
}

// A region asked, as find-region found it (`a.at`: its country's code, its level, its index):
// its outline and box
#let region(a) = regions-file(a.at.code).at(a.at.level).at(a.at.index)

// The marks' sizes on the page: a city's dot, a name's gap to it, an icon, a small water's ring,
// a small region's circle
#let dot = 2.4pt
#let gap = 2.5pt
#let icon-size = 11pt
#let ring-size = 4pt
#let circle-size = 9pt

// Lines by their points (a wall, a road, a railway, a front, a border of one's own): their style
#let line-styles = (
  wall: (paint: rgb("#5b3a1e"), thickness: 2.2pt, cap: "round", join: "round"),
  road: (paint: rgb("#c2410c"), thickness: 1.5pt, cap: "round", join: "round"),
  rail: (paint: luma(25), thickness: 1.2pt, dash: (4pt, 1.5pt), join: "round"),
  front: (paint: rgb("#b91c1c"), thickness: 1.8pt, dash: (5pt, 2pt), join: "round"),
  border: (paint: luma(40), thickness: 1pt, dash: "dash-dotted", join: "round"),
  line: (paint: rgb("#1d4ed8"), thickness: 1.4pt, join: "round"),
)

// Boxes joined (x0, y0, x1, y1 each): the box around them all
#let union(bs) = (calc.min(..bs.map(b => b.at(0))), calc.min(..bs.map(b => b.at(1))),
  calc.max(..bs.map(b => b.at(2))), calc.max(..bs.map(b => b.at(3))))
// On one axis: the part of (b0, b1) within d of (r0, r1), or its d nearest them
#let nearest(b0, b1, r0, r1, d) = if b1 < r0 - d { (calc.max(b0, b1 - d), b1) } else if b0 > r1 + d {
  (b0, calc.min(b1, b0 + d))
} else { (calc.max(b0, r0 - d), calc.min(b1, r1 + d)) }
// An area far larger than all the others together (Russia beside Europe's countries, in a
// group or shown: the Russian Empire beside the Congress of Vienna's Europe) framed only on
// its part nearest them, as large as half of them: the others stay large enough to see
// (`any`: every area may sprawl, a group's; else only one spanning a continent)
#let trimmed(boxes, any) = if boxes.len() < 2 { boxes } else {
  boxes.enumerate().map(((i, b)) => {
    let rest = union(boxes.enumerate().filter(((j, _)) => j != i).map(((_, c)) => c))
    // (shown countries alone: only one spanning a continent, Russia, Canada, China; never
    // France beside Haiti, nor a country holding the others, the United States and its states)
    let holds = b.at(0) <= rest.at(0) and b.at(1) <= rest.at(1) and b.at(2) >= rest.at(2) and b.at(3) >= rest.at(3)
    let sprawling = any or (b.at(2) - b.at(0) > 40 * atlas-scale and not holds)
    // (only one within the others' own size of them: Russia beside Europe's countries,
    // never Greenland beside Denmark, its part nearest them nothing but sea)
    let (dx, dy) = (rest.at(2) - rest.at(0), rest.at(3) - rest.at(1))
    let reaches = touches(b, (rest.at(0) - dx, rest.at(1) - dy, rest.at(2) + dx, rest.at(3) + dy))
    if sprawling and reaches and size(rest) > 0 and size(b) > 2 * size(rest) and size(union((rest, b))) > 4 * size(rest) {
      let (x0, x1) = nearest(b.at(0), b.at(2), rest.at(0), rest.at(2), (rest.at(2) - rest.at(0)) / 2)
      let (y0, y1) = nearest(b.at(1), b.at(3), rest.at(1), rest.at(3), (rest.at(3) - rest.at(1)) / 2)
      (x0, y0, x1, y1)
    } else { b }
  })
}

// An arrowhead: its tip at `tip`, pointing along (ux, uy)
#let head(tip, ux, uy, size, colour) = {
  let (x, y) = tip
  let (bx, by) = (x - ux * size, y - uy * size)
  place(polygon(fill: colour, (x, y), (bx + uy * size * 0.45, by - ux * size * 0.45), (bx - uy * size * 0.45, by + ux * size * 0.45)))
}
// The way from a point of the page to another: (x, y) a unit long, and its length in points
#let unit-of(a, b) = {
  let (dx, dy) = (b.at(0) - a.at(0), b.at(1) - a.at(1))
  let length = calc.sqrt(calc.pow(dx / 1pt, 2) + calc.pow(dy / 1pt, 2))
  if length == 0 { (1, 0, 0) } else { (dx / 1pt / length, dy / 1pt / length, length) }
}

// The map's parameters checked (locator, scale, parallels, lang, pole): the language its names
// are written in, the document's (text.lang) when one of the page's languages, or the one
// asked; another, or none: as written
#let map-language(lang, locator, scale, parallels, pole) = {
  if type(locator) != bool { panic("locator is true (a small map of where the map lies, in a corner) or false, not " + repr(locator)) }
  if type(scale) != bool { panic("scale is true (a scale bar in kilometres under the map) or false, not " + repr(scale)) }
  if type(parallels) != bool { panic("parallels is true (the equator, the tropics and the polar circles the map crosses) or false, not " + repr(parallels)) }
  let lang = if lang == auto { text.lang } else { lang }
  if lang != none and type(lang) != str { panic("lang is auto, none or a language's code (\"fr\"), not " + repr(lang)) }
  let lang = if lang in languages { lang } else { none }
  if pole not in (none, "north", "south") { panic("pole is \"north\" or \"south\" (a map centred on it), not " + repr(pole)) }
  lang
}

// The countries shown (a part of the world: its countries), the regions asked that are countries
// of the atlas, the groups: (shown-by: each name's codes, shown, as-country, regions: the others,
// sets: the groups, grouped: their countries)
#let read-shown(m, countries, regions, groups) = {
  let (past, year, shades, hatch, ..) = m
  let (all, history) = ((m.states)(), (m.borders)())
  // (a part of the world: its countries, today's)
  let shown-by = countries.map(n => {
    let part = if not past and country-code(n) == none { area-codes(n) } else { none }
    if part == none { (find-country(n, all: all, year: if past { year }, history: history),) } else { part }
  })
  let shown = shown-by.join(default: ()).dedup()
  // A region that is no region of the countries shown but a country of the atlas, shown as
  // one (Greenland among Denmark's regions: its own country in the atlas)
  let as-country = if past { () } else {
    regions.filter(n => type(n) == str and region-of(n, shown) == none and country-code(n) != none)
  }
  shown += as-country.map(n => country-code(n)).filter(c => c not in shown)
  let regions = regions.filter(n => n not in as-country)
  let sets = read-groups(groups, all: all, year: if past { year }, history: history)
  // Shades (a choropleth: values by country or region, map's checked them, their classes'
  // bounds): each class drawn as a group of its own, after the groups, in its shade (light to
  // dark; greys in black and white), never one of the groups' colours
  let groups-n = sets.len()
  let shade-written(v) = {
    let t = if type(v) == float and v == calc.round(v) { str(int(v)) } else { str(v) }
    if text.lang in comma-languages { t.replace(".", ",") } else { t }
  }
  if shades != none {
    let b = shades.breaks
    let k = b.len() + 1
    let members = range(k).map(_ => (countries: (), names: (), regions: ()))
    let held = sets.map(g => g.countries).join(default: ())
    for (name, v) in shades.values {
      let j = b.filter(x => v >= x).len()
      let code = country-code(name, all: all)
      if code == none and past { code = find-country(name, all: all, year: year, history: history) }
      if code != none {
        if code in held { panic("\"" + name + "\" is in a group and has a shade: one or the other") }
        members.at(j).countries.push(code)
        members.at(j).names.push(name)
      } else if region-of(name, shown) != none {
        members.at(j).regions.push(name)
      } else {
        // (neither: the country's refusal, saying what it has nearest; a region, its country shown)
        let _ = find-country(name, all: all, year: if past { year }, history: history)
      }
    }
    let label(j) = if k == 1 { shade-written(shades.values.values().first()) } else if j == 0 { "< " + shade-written(b.first()) } else if j == k - 1 {
      "≥ " + shade-written(b.last())
    } else { shade-written(b.at(j - 1)) + " – " + shade-written(b.at(j)) }
    let shade-of(j) = {
      let t = j / calc.max(1, k - 1) * 100%
      if hatch { luma(int(235 - 170 * j / calc.max(1, k - 1))) } else {
        rgb(color.mix((rgb("#fde9c4"), 100% - t), (rgb("#9a2418"), t), space: oklab))
      }
    }
    sets += members.enumerate().map(((j, m)) => (name: label(j), countries: m.countries, names: m.names,
      regions: m.regions, ruled: (), colour: none, shade: shade-of(j)))
  }
  let grouped = sets.map(g => g.countries).join(default: ())
  (shown-by: shown-by, shown: shown, as-country: as-country, regions: regions, sets: sets, grouped: grouped, groups-n: groups-n)
}

// Zones: an area that is no country nor region of the atlas (a country's emptiest part, a
// megalopolis, a basin), made of the countries or regions it covers, or spanning a few
// cities; outlined and tinted over the map, its name in the legend
// A shape of one's own (a range, a site, a zone of the lesson), as GeoJSON gives it (the
// document reads its file: json("range.geojson")): a FeatureCollection, a Feature or a
// geometry, its parts of the kinds `kinds` asked ("Polygon"…): (kind, coordinates) each
#let geojson-parts(g, what, kinds) = {
  let form = (what + ": a shape is GeoJSON, json(\"….geojson\"): a FeatureCollection, a Feature or a geometry ("
    + kinds.join(", ") + "), longitudes then latitudes in degrees")
  if type(g) != dictionary or "type" not in g { panic(form + "; not " + repr(g).slice(0, calc.min(80, repr(g).len()))) }
  if g.type == "FeatureCollection" {
    g.at("features", default: ()).map(f => geojson-parts(f, what, kinds)).join(default: ())
  } else if g.type == "Feature" {
    let geometry = g.at("geometry", default: none)
    if geometry == none { () } else { geojson-parts(geometry, what, kinds) }
  } else if g.type == "GeometryCollection" {
    g.at("geometries", default: ()).map(x => geojson-parts(x, what, kinds)).join(default: ())
  } else if g.type in kinds {
    ((g.type, g.coordinates),)
  } else {
    panic(form + "; not a " + repr(g.type))
  }
}
// A GeoJSON position (longitude, latitude) as the atlas keeps points
#let geojson-point(q, what) = {
  if type(q) != array or q.len() < 2 { panic(what + ": a GeoJSON position is (longitude, latitude), not " + repr(q)) }
  geo((q.at(1), q.at(0)), what)
}
// A shape's polygons: each its rings, the outer first then its holes, the atlas's points
#let geojson-polygons(g, what) = geojson-parts(g, what, ("Polygon", "MultiPolygon")).map(((kind, c)) =>
  if kind == "Polygon" { (c,) } else { c }).join(default: ()).map(polygon => polygon.map(ring =>
    unwrapped(ring.map(q => geojson-point(q, what))))).filter(polygon => polygon.len() > 0 and polygon.first().len() >= 3)
// A shape's lines: each its points
#let geojson-lines(g, what) = geojson-parts(g, what, ("LineString", "MultiLineString")).map(((kind, c)) =>
  if kind == "LineString" { (c,) } else { c }).join(default: ()).map(line =>
    unwrapped(line.map(q => geojson-point(q, what)))).filter(line => line.len() >= 2)

#let read-zones(m, zones) = {
  let (past, year, ..) = m
  let (all, history) = ((m.states)(), (m.borders)())
  let zones = if type(zones) == dictionary { (zones,) } else { zones }
  let zone-sets = zones.map(z => {
    if type(z) != dictionary or "legend" not in z {
      panic("a zone is (legend: \"…\", regions: (…), countries: (…), places: (…), around: (…), shape: json(\"….geojson\"), colour: \"…\"): what the legend says of it, what it covers, its colour if the lesson says one")
    }
    for key in z.keys() {
      if key not in ("legend", "countries", "regions", "places", "around", "shape", "colour") {
        panic("a zone holds a legend, countries, regions, places, around, a shape and a colour, not \"" + key + "\"")
      }
    }
    let z = z + (name: z.legend)
    let listed(key) = { let v = z.at(key, default: ()); if type(v) == str { (v,) } else { v } }
    // (around: its outline, by points of latitude and longitude, when no region nor city makes it)
    let around = z.at("around", default: ())
    if type(around) != array or (around.len() > 0 and around.len() < 3) {
      panic("the zone \"" + z.name + "\": around is its outline, three points (latitude, longitude) at least")
    }
    // (shape: its own outline, GeoJSON's polygons, holes and all)
    let shape = if "shape" in z { geojson-polygons(z.shape, "the zone \"" + z.name + "\"") } else { () }
    if listed("countries").len() + listed("regions").len() + listed("places").len() + around.len() + shape.len() == 0 {
      panic("the zone \"" + z.name + "\" covers nothing: the regions or countries it covers, the cities it spans, or its outline (around, or a shape of polygons)")
    }
    (name: z.name, countries: listed("countries").map(n => find-country(n, all: all, year: if past { year }, history: history)),
      regions: listed("regions"), places: listed("places"), around: unwrapped(around.map(q => geo(q, "the zone \"" + z.name + "\""))),
      shape: shape, colour: colour-of(z.at("colour", default: none), "the zone \"" + z.name + "\""))
  })
  zone-sets
}

// The groups' and zones' colours, one each: (area-colours: theirs in the palette, groups' then
// zones', group-colours: the groups')
#let area-colours(m) = {
  let (sets, zone-sets, past, groups-n, ..) = m
  if groups-n + zone-sets.len() > palette.len() {
    panic("at most " + str(palette.len()) + " groups and zones on a map, one colour each: join some")
  }
  // Their colours: each group's and zone's asked, then the groups' others in the palette's
  // order, the zones' others the blues and purple first (an orange zone over an orange group
  // is never told apart)
  let area-colours = colours-for(
    sets.slice(0, groups-n).map(g => (g.colour, "the group \"" + g.name + "\"", range(palette.len())))
      + zone-sets.map(z => (z.colour, "the zone \"" + z.name + "\"", (1, 3, 2, 4, 0, 5, 6, 7))))
  let group-colours = area-colours.slice(0, groups-n)
  if past and zone-sets.any(z => z.regions.len() > 0) {
    panic("no regions on a map of a past year: the atlas's regions are today's; its states only")
  }
  (area-colours: area-colours, group-colours: group-colours)
}

// The towns drawn and the points asked: (about: the countries the map is about, among: their
// frames, valued: the cities valued, towns, town-icons: each town's icon, if any)
#let read-towns(m, cities, values, asked-points) = {
  let (shown, grouped, zone-sets, value-unit, draw-icon, ..) = m
  let (all, history) = ((m.states)(), (m.borders)())
  // The countries the map is about: those shown, grouped or in a zone
  let about = shown + grouped.filter(code => code not in shown)
  about += zone-sets.map(z => z.countries).join(default: ()).filter(code => code not in about).dedup()
  // Values: a city's circle, its area as its value (proportional circles: the largest cities'
  // population, given with their source); the cities valued are shown. The atlas's own
  // populations are population()'s, asked by name: never taken for numbers of the map's own
  if values != (:) and value-unit == none {
    panic("circles need their unit, as the legend writes it: (values: …, unit: \"millions d'habitants\")")
  }
  for (name, v) in values {
    if type(v) not in (int, float) or v <= 0 { panic("a value is a number above 0: \"" + name + "\": " + repr(v)) }
  }
  // (the map's countries, by their frames: a city on none of them said, its homonym never taken)
  let among = about.map(code => (code, all.at(code).f))
  let asked-towns = cities.map(name => (name: name, city: find-city(name, about, history: history, among: among)))
  let valued = values.pairs().map(((n, v)) => (name: n, city: find-city(n, about, history: history, among: among), value: v))
  // The towns drawn, each city of the atlas once, by the city found, not the name asked: a
  // city asked twice, by one name or two ("Séville" and "Seville"), in cities, values, points
  // or the places routes and flows pass, is one dot and one name, its first asking's
  let towns = ()
  for t in asked-towns + valued.map(c => (name: c.name, city: c.city)) {
    if towns.all(u => u.city != t.city) { towns.push(t) }
  }
  // Points: at a place of the atlas (a city: its dot and name) or by their coordinates (a site,
  // a camp, a town the atlas lacks: a dot and its name); with an icon instead of the dot, the
  // legend saying what it stands for. Each town's icon, if any: (word, label: its legend)
  let town-icons = towns.map(_ => none)
  let asked-points = if type(asked-points) == dictionary { (asked-points,) } else { asked-points }
  let point-form = "a point is (at: \"Rouen\" or (latitude, longitude), name: \"…\", icon: \"harbor\", legend: \"…\"): where (a place of the atlas, or coordinates and the name written), its icon, what the legend says of it"
  for p in asked-points {
    if type(p) != dictionary or "at" not in p { panic(point-form) }
    for key in p.keys() {
      if key not in ("at", "name", "icon", "legend") { panic("a point holds at, a name, an icon and a legend, not \"" + key + "\"") }
    }
    let icon = p.at("icon", default: none)
    let legend = p.at("legend", default: none)
    if legend != none and icon == none { panic("a point's legend says what its icon stands for: (at: …, icon: \"harbor\", legend: \"" + str(legend) + "\")") }
    if icon != none and draw-icon == none { panic("icon-set: none draws no icon: icon-set: auto (the map's own) or a function drawing them") }
    let spec = if icon == none { none } else { (word: icon, label: legend) }
    if type(p.at) == str {
      if "name" in p { panic("a point at a place of the atlas (\"" + p.at + "\") is named as the atlas names it: a name only for one by its coordinates") }
      let city = find-city(p.at, about, history: history, among: among)
      let i = towns.position(t => t.city == city)
      if i == none {
        towns.push((name: p.at, city: city))
        town-icons.push(spec)
      } else if spec != none { town-icons.at(i) = spec }
    } else {
      let name = p.at("name", default: none)
      if name == none and icon == none { panic("a point by its coordinates has a name, or an icon: what it shows") }
      let (x, y) = geo(p.at, "the point " + repr(if name != none { name } else { icon }))
      towns.push((name: name, city: (x: x, y: y, cap: false)))
      town-icons.push(spec)
    }
  }
  (about: about, among: among, valued: valued, towns: towns, town-icons: town-icons)
}

// Lines as asked, checked: (name, style, at: their points)
#let read-lines(asked-lines) = {
  let asked-lines = if type(asked-lines) == dictionary { (asked-lines,) } else { asked-lines }
  let traced = asked-lines.map(l => {
    if type(l) != dictionary or ("through" not in l and "shape" not in l) {
      panic("a line is (name: \"…\", through: ((latitude, longitude), …), style: \"wall\"): its name, its points in their order, its style; or its shape, json(\"….geojson\"), in place of through")
    }
    for key in l.keys() {
      if key not in ("name", "through", "shape", "style") { panic("a line holds a name, through or a shape, and a style, not \"" + key + "\"") }
    }
    if "through" in l and "shape" in l { panic("a line goes through its points or has a shape, not both") }
    let style = l.at("style", default: "line")
    if style not in line-styles {
      panic("a line's style is " + line-styles.keys().map(repr).join(", ") + ", not " + repr(style))
    }
    let name = l.at("name", default: none)
    // (a shape: GeoJSON's lines, each a line of that style, the legend naming the first)
    if "shape" in l {
      let parts = geojson-lines(l.shape, "the line " + repr(name))
      if parts.len() == 0 { panic("the line " + repr(name) + "'s shape holds no line of two points") }
      return parts.enumerate().map(((i, at)) => (name: if i == 0 { name }, style: style, at: at))
    }
    if type(l.through) != array or l.through.len() < 2 { panic("a line goes through two points (latitude, longitude) at least") }
    // (each point on the side of the 180th meridian nearest the one before: a line across the
    // Pacific the short way, as a way is)
    ((name: name, style: style, at: unwrapped(l.through.map(q => geo(q, "the line " + repr(name))))),)
  }).join(default: ())
  traced
}

// Routes and flows: the places they pass, a sea route's way over the sea, the cities they pass
// among the towns: (moving: any of them, trips: the routes, arrows: the flows, towns)
#let read-moving(m, routes, flows) = {
  let (past, about, towns, ..) = m
  let (all, history) = ((m.states)(), (m.borders)())
  let moving = routes.len() + flows.len() > 0
  let (trips, arrows) = ((), ())
  if moving {
    let ways = cbor("ways.cbor")
    let (waters-all, reliefs-all) = (places-file("waters.cbor"), places-file("reliefs.cbor"))
    // (a past year's states the places they pass, by their names then)
    let then = if past { all } else { none }
    if routes.len() > 0 { trips = read-routes(routes, about, ways, waters-all, reliefs-all, all: then, history: history) }
    if flows.len() > 0 { arrows = read-flows(flows, about, ways, waters-all, reliefs-all, all: then, history: history) }
    // The cities they pass, a red dot each (once)
    let passed = trips.map(t => t.stops).join(default: ()) + arrows.map(f => f.from.places + f.to.places).join(default: ())
    for p in passed.filter(p => p.kind == "city") {
      if towns.all(t => t.city != p.city) { towns.push((name: p.name, city: p.city)) }
    }
  }
  (moving: moving, trips: trips, arrows: arrows, towns: towns)
}

// The routes' and flows' colours, one a route and one a kind of flow, in their order: (kinds,
// line-colours, ink: a route's or a kind's colour by its place among them)
#let route-colours(m) = {
  let (trips, arrows, ..) = m
  let kinds = arrows.map(f => f.kind).dedup()
  if trips.len() + kinds.len() > palette.len() {
    panic("at most " + str(palette.len()) + " routes and kinds of flows on a map, one colour each: join some")
  }
  // (each route's and kind's asked, a kind's by any of its flows, one: two refused, said)
  let kind-colour(k) = {
    let asked = arrows.filter(f => f.kind == k).map(f => f.colour).filter(c => c != none).dedup()
    if asked.len() > 1 {
      panic("the flows of " + repr(k) + " are " + asked.map(i => repr(colour-names.at(i))).join(" and ") + ": a kind of flow is one colour")
    }
    asked.at(0, default: none)
  }
  let line-colours = colours-for(
    trips.map(t => (t.colour, "the route \"" + t.name + "\"", range(palette.len())))
      + kinds.map(k => (kind-colour(k), "the flows of " + repr(k), range(palette.len()))))
  let ink(i) = palette.at(line-colours.at(i)).darken(15%)
  (kinds: kinds, line-colours: line-colours, ink: ink)
}

// The regions asked (by themselves, in a group, in a zone), the zones' cities, the rivers,
// reliefs and waters found: (areas, group-areas, zone-areas, zone-towns, lines: the rivers,
// lands: the reliefs, seas: the waters)
#let find-places(m, rivers, reliefs, waters) = {
  let (past, regions, sets, shown, about, zone-sets, among, ..) = m
  let (all, history) = ((m.states)(), (m.borders)())
  if past and (regions.len() > 0 or sets.any(g => g.regions.len() > 0)) {
    panic("no regions on a map of a past year: the atlas's regions are today's; its states only")
  }
  let areas = regions.map(name => (name: name, at: find-region(name, shown, history: history)))
  let group-areas = sets.enumerate().map(((i, g)) => g.regions.map(name => (name: name, at: find-region(name, about, history: history), group: i))).join(default: ())
  let zone-areas = zone-sets.map(z => z.regions.map(name => (name: name, at: find-region(name, about, history: history)))) 
  let zone-towns = zone-sets.map(z => z.places.map(name => find-city(name, about, history: history, among: among)))
  let near = if about.len() == 0 { none } else {
    let bs = about.map(code => all.at(code).b)
    (calc.min(..bs.map(b => b.at(0))), calc.min(..bs.map(b => b.at(1))),
     calc.max(..bs.map(b => b.at(2))), calc.max(..bs.map(b => b.at(3))))
  }
  let lines = if rivers.len() == 0 { () } else {
    let all = places-file("rivers.cbor")
    rivers.map(name => (name: name, item: find-in(all, name, "river", near, history: history)))
  }
  let lands = if reliefs.len() == 0 { () } else {
    let all = places-file("reliefs.cbor")
    reliefs.map(name => (name: name, item: find-in(all, name, "relief", near, history: history)))
  }
  let seas = if waters.len() == 0 { () } else {
    let all = places-file("waters.cbor")
    waters.map(name => (name: name, item: find-in(all, name, "water", near, history: history)))
  }
  (areas: areas, group-areas: group-areas, zone-areas: zone-areas, zone-towns: zone-towns, lines: lines,
    lands: lands, seas: seas)
}

// A frame asked (a continent, a part of the world, a country, a region, a sea): its boxes, it
// alone, whatever else is drawn (an empire's lands in Africa framed on Africa, the rest cut)
#let asked-frame(m, frame) = {
  let (past, about, ..) = m
  let atlas = atlas-of()
  let all = (m.states)()
  let asked = if type(frame) == str { (frame,) } else { frame }
  let (reliefs-all, waters-all) = (places-file("reliefs.cbor"), places-file("waters.cbor"))
  asked.map(name => {
    let key = fold(name)
    let code = country-code(name, all: all)
    // (a region of the map's own countries before a country elsewhere of its name: Georgia,
    // the state, on a map of the United States)
    let own = if past or (code != none and code in about) { none } else { region-of(name, about) }
    if own != none { return region((at: own)).b }
    if code != none { return all.at(code).f }
    let found = reliefs-all.filter(x => key in x.k) + waters-all.filter(x => key in x.k)
    let r = if past or found.len() > 0 { none } else { region-of(name, about) }
    if r != none { return region((at: r)).b }
    // (a part of the world: its countries, today's, as when shown, Russia cut to its part
    // nearest the others)
    let part = if found.len() == 0 { area-codes(name) } else { none }
    if part != none { return union(trimmed(part.map(c => atlas.countries.at(c).f), false)) }
    if found.len() == 0 {
      panic("no place called \"" + name + "\" to frame the map on (a continent or a part of one, a country, a region of a country shown, a sea): another, or leave the frame out")
    }
    found.sorted(key: x => -size(x.b)).first().b
  })
}

// The frame's boxes: the countries, regions, groups and cities asked; else the rivers, reliefs
// and waters (an ocean only when nothing smaller is); a frame asked alone: (boxes, framed)
#let frame-boxes(m, frame) = {
  let (shown, areas, towns, sets, grouped, group-areas, zone-sets, zone-areas, zone-towns, traced, trips, arrows,
    lines, lands, seas, s, ..) = m
  let all = (m.states)()
  let boxes = shown.map(code => all.at(code).f) + areas.map(a => region(a).b)
  let points = towns.map(t => (t.city.x, t.city.y, t.city.x, t.city.y))
  // (with groups, the cities weighed with the areas, as ever; shown countries alone weighed
  // against each other only: a country is never cut to its cities)
  let weighed = sets.len() > 0 or shown.len() + areas.len() > 1
  if sets.len() > 0 {
    boxes += points
    boxes += grouped.filter(code => code not in shown).map(code => all.at(code).f)
    boxes += group-areas.map(a => region(a).b)
  }
  if weighed { boxes = trimmed(boxes, sets.len() > 0) }
  if sets.len() == 0 { boxes += points }
  // Zones framed whole
  for (z, (zas, zts)) in zone-sets.zip(zone-areas.zip(zone-towns)) {
    boxes += z.countries.map(code => all.at(code).f) + zas.map(a => region(a).b)
    boxes += zts.map(c => (c.x, c.y, c.x, c.y))
    boxes += z.around.map(((x, y)) => (x, y, x, y))
    boxes += z.shape.map(polygon => bounds(polygon))
  }
  // Every line framed whole
  for l in traced { boxes += l.at.map(((x, y)) => (x, y, x, y)) }
  // Every route's way and every flow's ends framed
  for t in trips {
    let (xs, ys) = (t.way.map(p => p.at(0)), t.way.map(p => p.at(1)))
    boxes.push((calc.min(..xs), calc.min(..ys), calc.max(..xs), calc.max(..ys)))
  }
  for f in arrows {
    for (x, y) in (f.from.at, f.to.at) { boxes.push((x, y, x, y)) }
    // A region's places whole (a country's main part)
    for p in (f.from, f.to).filter(s => s.name != none).map(s => s.places).join(default: ()) {
      boxes.push(if p.kind == "country" { p.f } else { (..p.xy, ..p.xy) })
    }
  }
  if boxes.len() == 0 { boxes = lines.map(l => l.item.b) + lands.map(l => l.item.b) }
  if boxes.len() == 0 {
    let small = seas.filter(w => calc.max(w.item.b.at(2) - w.item.b.at(0), w.item.b.at(3) - w.item.b.at(1)) <= 30 * s)
    boxes = (if small.len() > 0 { small } else { seas }).map(w => w.item.b)
  }
  let framed = frame != none
  if framed {
    boxes = asked-frame(m, frame)
  }
  if boxes.len() == 0 { panic("a map shows at least one country, city, region, group, zone, route, flow, river, relief, water, point or line") }
  (boxes: boxes, framed: framed)
}

// The frame's extent: (boxes: with a place for each river's, relief's or water's name, k: a
// longitude's shortening, cx, cy: its middle, w, h: its size, in the atlas's units)
#let frame-extent(m, least) = {
  let (boxes, framed, seas, lands, lines, moving, s, ..) = m
  // A river, relief or water asked has a place for its name in the frame: the nearest one
  // added when it has none (the Atlantic beside France)
  let around = (
    calc.min(..boxes.map(b => b.at(0))), calc.min(..boxes.map(b => b.at(1))),
    calc.max(..boxes.map(b => b.at(2))), calc.max(..boxes.map(b => b.at(3))),
  )
  let (mx, my) = ((around.at(0) + around.at(2)) / 2, (around.at(1) + around.at(3)) / 2)
  let within((x, y)) = x >= around.at(0) and x <= around.at(2) and y >= around.at(1) and y <= around.at(3)
  let candidates = seas.map(w => w.item.at) + lands.map(l => l.item.at) + lines.map(l => l.item.l.flatten().chunks(2))
  for places in if framed { () } else { candidates } {
    if places.len() > 0 and not places.any(within) {
      let (x, y) = places.sorted(key: ((x, y)) => calc.abs(x - mx) + calc.abs(y - my)).first()
      boxes.push((x, y, x, y))
    }
  }
  let xs = boxes.map(b => b.at(0)) + boxes.map(b => b.at(2))
  let ys = boxes.map(b => b.at(1)) + boxes.map(b => b.at(3))
  // Equirectangular around the frame's middle latitude: true enough for a country
  let k = calc.cos((calc.min(..ys) + calc.max(..ys)) / 2 / s * 1deg)
  // With routes or flows, the world's smallest part holding them (across the 180th meridian
  // when it is: the Pacific's middle); without, that part too when it is narrower than from
  // the westmost to the eastmost (Fiji's islands, points on either side of the 180th meridian)
  let (x0, x1) = {
    let (a, b) = spread(boxes)
    if moving or b - a < calc.max(..xs) - calc.min(..xs) - s { (a * k, b * k) } else { (calc.min(..xs) * k, calc.max(..xs) * k) }
  }
  let (y0, y1) = (calc.min(..ys), calc.max(..ys))
  // Room around (a tenth, a few degrees at least: a city alone shows its region)
  let least = least * s
  let (cx, cy) = ((x0 + x1) / 2, (y0 + y1) / 2)
  let (w, h) = (calc.max(x1 - x0, least) * 1.2, calc.max(y1 - y0, least) * 1.2)
  // Neither a strip nor a band: a long country (Chile) shows its neighbours, its names fit
  let (w, h) = (calc.max(w, h * 0.75), calc.max(h, w * 0.55))
  // Never more than the world once
  let (w, h) = if moving { (calc.min(w, 360 * s * k), calc.min(h, 180 * s)) } else { (w, h) }
  (boxes: boxes, k: k, cx: cx, cy: cy, w: w, h: h)
}

// With routes and flows, the names of the places they pass whole within the frame: grown
// until each has room around its place (half its width each side, its height above and
// below), the scale found again each time
#let names-room(m, width, height) = {
  let (towns, trips, arrows, k, s, cx, cy, w, h, ..) = m
  let names = towns.filter(t => t.name != none).map(t => (t.city.x, t.city.y, t.name))
  names += trips.map(t => t.stops.zip(if t.by == "sea" { t.at } else { t.stops.map(p => p.xy) })
    .filter(((p, at)) => p.kind != "city" and at != none).map(((p, at)) => (..at, p.name))).join(default: ())
  names += arrows.map(f => (f.from, f.to).map(e => (..e.at, if e.name != none { e.name } else { e.places.first().name })))
    .join(default: ()).filter(n => towns.all(t => t.name != n.at(2)))
  let sizes = names.map(n => measure(text(8pt, n.at(2))))
  for _ in range(2) {
    let unit = calc.min(width / w, height / h)
    let (l, r, b, t) = (cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2)
    for ((x, y, _), m) in names.zip(sizes) {
      let x = x * k
      let x = x + calc.round((cx - x) / (360 * s * k)) * 360 * s * k  // the turn nearest the frame
      let (dx, dy) = ((m.width / 2 + 3pt) / unit, (m.height + 6pt) / unit)
      (l, r, b, t) = (calc.min(l, x - dx), calc.max(r, x + dx), calc.min(b, y - dy), calc.max(t, y + dy))
    }
    (cx, cy) = ((l + r) / 2, (b + t) / 2)
    (w, h) = (calc.min(r - l, 360 * s * k), calc.min(t - b, 180 * s))
  }
  (cx: cx, cy: cy, w: w, h: h)
}

// The projection: the scale (`unit`, a length per atlas unit) fitting the frame in width ×
// height, a point's place on the page (px, py; `flat` centred on a pole), the frame's box
// (left, right, `frame`), whether a point is in it (`inside`)
// Centred on a pole (the Arctic, Antarctica): azimuthal equidistant, a point as far from
// the middle as from the pole, in the direction of its longitude (Greenwich down for the
// north, up for the south); framed on what is shown, down to 50° of latitude at most
#let map-projection(m, width, height) = {
  let (boxes, pole, s, k, cx, cy, w, h, ..) = m
  let sign = if pole == "south" { -1 } else { 1 }
  let flat((x, y)) = {
    let (r, a) = (90 * s - sign * y, x / s * 1deg)
    (r * calc.sin(a), -sign * r * calc.cos(a))
  }
  // (a long side cut every degree first: a parallel, the 49th between the United States and
  // Canada, drawn as the arc it is)
  let curved(points, closed: true) = {
    let out = ()
    for (i, b) in points.enumerate() {
      if i > 0 or closed {
        let a = points.at(i - 1)
        let n = calc.ceil(calc.max(calc.abs(b.at(0) - a.at(0)), calc.abs(b.at(1) - a.at(1))) / s)
        for j in range(1, n) { out.push((a.at(0) + (b.at(0) - a.at(0)) * j / n, a.at(1) + (b.at(1) - a.at(1)) * j / n)) }
      }
      out.push(b)
    }
    out
  }
  let reach = if pole == none { 0 } else {
    calc.min(calc.max(..boxes.map(b => 90 * s - sign * (if sign > 0 { b.at(1) } else { b.at(3) }))), 40 * s)
  }
  if pole != none {
    // (each box's edges along its parallels, cut to that reach, as drawn)
    let points = boxes.map(b => range(13).map(i => b.at(0) + (b.at(2) - b.at(0)) * i / 12).map(x => (b.at(1), b.at(3))
      .map(y => (x, if sign > 0 { calc.max(y, 90 * s - reach) } else { calc.min(y, reach - 90 * s) })))).flatten().chunks(2)
      .map(flat)
    let (xs, ys) = (points.map(q => q.at(0)), points.map(q => q.at(1)))
    (cx, cy) = ((calc.min(..xs) + calc.max(..xs)) / 2, (calc.min(..ys) + calc.max(..ys)) / 2)
    (w, h) = ((calc.max(..xs) - calc.min(..xs)) * 1.1, (calc.max(..ys) - calc.min(..ys)) * 1.1)
    (w, h) = (calc.max(w, h * 0.75, 8 * s), calc.max(h, w * 0.55, 8 * s))
    k = 1
  }
  let unit = calc.min(width / w, height / h)  // a length per atlas unit
  let (bw, bh) = (w * unit, h * unit)
  let px(x) = (x * k - (cx - w / 2)) * unit
  let py(y) = ((cy + h / 2) - y) * unit
  let left = (cx - w / 2) / k
  let right = (cx + w / 2) / k
  let frame = (left, cy - h / 2, right, cy + h / 2)
  // (a point of the atlas within the frame: as drawn, when centred on a pole)
  let inside(q) = {
    let (x, y) = if pole == none { q } else { flat(q) }
    x >= left and x <= right and y >= cy - h / 2 and y <= cy + h / 2
  }
  (sign: sign, flat: flat, curved: curved, k: k, cx: cx, cy: cy, w: w, h: h, unit: unit, bw: bw, bh: bh, px: px,
    py: py, left: left, right: right, frame: frame, inside: inside)
}

// What outlines are drawn with: cut to the frame, a little beyond (fx0, fx1, fy0, fy1; clipped,
// runs), thinned, seen a turn east or west too (spans, moved), drawn (ring)
#let map-clip(m) = {
  let (pole, s, sign, flat, curved, cy, h, left, right, px, py, moving, ..) = m
  // A ring cut to the frame, a little beyond (Sutherland-Hodgman): what isn't seen isn't
  // drawn, the figure stays light
  let (fx0, fx1) = (left - (right - left) * 0.05, right + (right - left) * 0.05)
  let (fy0, fy1) = (cy - h * 0.55, cy + h * 0.55)
  let cut(points, keep, cross) = {
    let out = ()
    for (i, b) in points.enumerate() {
      let a = points.at(i - 1)
      if keep(b) {
        if not keep(a) { out.push(cross(a, b)) }
        out.push(b)
      } else if keep(a) { out.push(cross(a, b)) }
    }
    out
  }
  let at-x(a, b, x) = (x, a.at(1) + (b.at(1) - a.at(1)) * (x - a.at(0)) / (b.at(0) - a.at(0)))
  let at-y(a, b, y) = (a.at(0) + (b.at(0) - a.at(0)) * (y - a.at(1)) / (b.at(1) - a.at(1)), y)
  let clipped(points) = {
    let p = cut(points, q => q.at(0) >= fx0, (a, b) => at-x(a, b, fx0))
    if p.len() > 0 { p = cut(p, q => q.at(0) <= fx1, (a, b) => at-x(a, b, fx1)) }
    if p.len() > 0 { p = cut(p, q => q.at(1) >= fy0, (a, b) => at-y(a, b, fy0)) }
    if p.len() > 0 { p = cut(p, q => q.at(1) <= fy1, (a, b) => at-y(a, b, fy1)) }
    p
  }
  // Points as drawn (thin), a point square of the page its cell
  // (centred on a pole, every coast of the Arctic in the frame: a point and a half)
  let step = if pole != none { 1.6 } else { 1 }
  let thinned(points) = thin(points.map(q => (px(q.at(0)), py(q.at(1)))), step)
  // A river's lines: the runs of points within the frame (a little beyond), one point past
  let runs(points) = {
    let out = ()
    let run = ()
    for (i, q) in points.enumerate() {
      let wide = q.at(0) >= fx0 and q.at(0) <= fx1 and q.at(1) >= fy0 and q.at(1) <= fy1
      if wide {
        if run.len() == 0 and i > 0 { run.push(points.at(i - 1)) }
        run.push(q)
      } else if run.len() > 0 {
        run.push(q)
        out.push(run)
        run = ()
      }
    }
    if run.len() > 0 { out.push(run) }
    out.filter(r => r.len() >= 2)
  }
  // With routes or flows, the world drawn round: what lies a turn east or west drawn there
  // too (Alaska beside Asia on a map of the Pacific)
  let full = 360 * s
  // (and on a frame across the 180th meridian: what lies beyond it drawn there, Fiji's east)
  let spans = if pole == none and (moving or left < -180 * s or right > 180 * s) { (0, full, -full) } else { (0,) }
  let moved(points, d) = if d == 0 { points } else { points.map(((x, y)) => (x + d, y)) }
  // (its sides but the seams, as lines: each run from one seam to the next)
  let unseamed(points, seam) = {
    let pieces = ((points.first(),),)
    for (a, b) in (..points, points.first()).windows(2) {
      if seam(a, b) { pieces.push((b,)) } else { pieces.last().push(b) }
    }
    // (the last run on into the first when the ring's start is no seam: one line, no break)
    if pieces.len() > 1 and pieces.last().len() >= 2 {
      pieces = (pieces.last() + pieces.first().slice(1), ..pieces.slice(1, -1))
    }
    pieces.filter(p => p.len() >= 2)
  }
  // A ring drawn: `cut` its shape's sides along the 180th meridian (meridian-sides of all its
  // rings; its own alone by default)
  let ring(points, fill, stroke, b: none, cut: none) = {
    let cut = if cut == none { meridian-sides((points,)) } else { cut }
    let seam(a, b) = seam-side(a, b, cut, sign: if pole == none { none } else { sign })
    let seams = (..points, points.first()).windows(2).filter(((a, b)) => seam(a, b))
    let seamed = stroke != none and seams.len() > 0
    let lines(runs-of, stroke) = for run in runs-of {
      let line = thinned(run)
      if line.len() >= 2 { place(curve(stroke: stroke, curve.move(line.first()), ..line.slice(1).map(curve.line))) }
    }
    // (its seams covered in its own colour: two parts of a land side by side, the page showed
    // through between them, a pale line down Chukotka; an opaque colour only, a tint left alone)
    let cover = if seams.len() > 0 and type(fill) == color and fill.components().last() == 100% {
      (paint: fill, thickness: 0.8pt)
    }
    // (its points on the page's plane, a copy moved by `d`: its sides cut to the frame)
    let on-plane(points, d) = if pole != none { runs(curved(points, closed: false).map(flat)) } else { runs(moved(points, d)) }
    // (a copy moved round the world drawn only where it meets the frame: on a world map
    // crossed by routes, each ring is worked out once, not three times)
    for d in if pole != none { (0,) } else { copies(b, spans, (fx0, fy0, fx1, fy1)) } {
      let kept = thinned(clipped(if pole != none { curved(points).map(flat) } else { moved(points, d) }))
      if kept.len() >= 3 {
        place(polygon(fill: fill, stroke: if seamed { none } else { stroke }, ..kept))
        if cover != none { for side in seams { lines(on-plane(side, d), cover) } }
        if seamed { for piece in unseamed(points, seam) { lines(on-plane(piece, d), stroke) } }
      }
    }
  }
  (fx0: fx0, fx1: fx1, fy0: fy0, fy1: fy1, clipped: clipped, thinned: thinned, runs: runs, full: full,
    spans: spans, moved: moved, ring: ring)
}

// The atlas's points on the page: (near-frame, seen-x, page, shape-page, place-of, river-place)
#let map-page(m) = {
  let (pole, s, sign, cx, cy, w, h, k, spans, fx0, fx1, fy0, fy1, flat, px, py, left, right, inside, moved, runs,
    ..) = m
  let near-frame(b) = if pole != none {
    // (centred on a pole: what comes within the frame's corners of it)
    90 * s - sign * (if sign > 0 { b.at(3) } else { b.at(1) }) <= calc.sqrt(calc.pow(calc.abs(cx) + w / 2, 2) + calc.pow(calc.abs(cy) + h / 2, 2))
  } else { spans.any(d => touches((b.at(0) + d, b.at(1), b.at(2) + d, b.at(3)), (fx0, fy0, fx1, fy1))) }
  // A point where it is seen (a turn east or west, with routes or flows)
  let seen-x(x) = if pole != none { x } else {
    let found = spans.map(d => x + d).find(x => x >= fx0 and x <= fx1)
    if found == none { x } else { found }
  }
  // A point of the atlas on the page
  let page((x, y)) = if pole != none { let (u, v) = flat((x, y)); (px(u), py(v)) } else { (px(seen-x(x)), py(y)) }
  // A shape's points on the page, all on one side of the world (the turn putting its middle
  // nearest the frame's): a line or an outline across the 180th meridian never split in two
  let shape-page(points) = if pole != none or points.len() == 0 { points.map(page) } else {
    let xs = points.map(q => q.at(0))
    let mid = (calc.min(..xs) + calc.max(..xs)) / 2
    let d = spans.sorted(key: d => calc.abs(mid + d - (left + right) / 2)).first()
    points.map(((x, y)) => (px(x + d), py(y)))
  }
  // Where a name goes: a region's, relief's or water's first place in the frame; a river's
  // middle point within it
  let place-of(item) = {
    let found = spans.map(d => moved(item.at, d)).join().filter(inside)
    // (the one nearest the frame's middle)
    let off(q) = {
      let (x, y) = if pole != none { flat(q) } else { (q.at(0) * k, q.at(1)) }
      calc.abs(x - cx) / w + calc.abs(y - cy) / h
    }
    if found.len() == 0 { none } else { found.sorted(key: off).first() }
  }
  let river-place(item) = {
    let pts = if pole != none { item.l.join().filter(inside) } else {
      spans.map(d => item.l.map(p => runs(moved(p, d)))).join().flatten().chunks(2).filter(inside)
    }
    if pts.len() == 0 { none } else { pts.at(calc.div-euclid(pts.len(), 2)) }
  }
  (near-frame: near-frame, seen-x: seen-x, page: page, shape-page: shape-page, place-of: place-of,
    river-place: river-place)
}

// The countries' outlines as drawn (coarse, outline, drawn-of), the countries around
// (`others`: their codes), a past state's approximate borders (approximate, dashed)
#let map-outlines(m) = {
  let (pole, fx0, fx1, s, past, year, areas, group-areas, about, near-frame, runs, flat, spans, moved, thinned,
    ..) = m
  let (all, history) = ((m.states)(), (m.borders)())
  // A country's outline at the frame's scale: on a wide frame (a continent or more), its
  // coarse one ("q": simplified for a world map, its specks left out), the same borders as
  // its neighbours'; its full one else (a country, a region, an inset)
  let coarse = pole != none or fx1 - fx0 >= COARSE * s
  let coarse-of = if coarse { coarse-outlines(year, history) } else { (:) }
  // (a country whose regions are drawn: the outline they make, their edges' own points; its
  // own, another source's coarser line, ran beside them, the regions over it here and there)
  let regioned = if past or coarse { () } else { (areas + group-areas).map(a => a.at.code).dedup() }
  let outline(code) = {
    let own = if code in regioned { regions-file(code).outline } else { () }
    if own.len() > 0 { own } else { coarse-of.at(code, default: all.at(code).r) }
  }
  // A country as the map draws it: its outline without its own copy of a far part the atlas
  // has as a place of its own (France's La Réunion, Portugal's Azores: Natural Earth's
  // countries hold them, coarse), and those parts on their own outline instead, in its style:
  // each such island drawn once, on its finer outline, whatever the map (today's only)
  let parts-of = if past { (:) } else {
    let found = (:)
    for (code, c) in all.pairs().filter(((_, c)) => "t" in c and "o" in c) {
      found.insert(c.o, found.at(c.o, default: ()) + (code,))
    }
    found
  }
  let drawn-of(code) = {
    let parts = parts-of.at(code, default: ())
    if parts.len() == 0 { return outline(code) }
    without-copies(outline(code), parts.map(p => all.at(p).b)) + parts.map(outline).join(default: ())
  }
  // (a country's far part drawn with it: its rings are its country's)
  let others = all.pairs().filter(((code, c)) => code not in about and "t" not in c and near-frame(c.b))
    .map(((code, _)) => code)
  // A past state whose borders are approximate ("a": made of today's divisions, the history's
  // tools/atlas-past-fills.json): the part of its outline they make ("l": not its coast, nor a
  // border of a state known) drawn dashed over its outline, over a line of its own colour that
  // hides it there; the legend says so
  let approximate(code) = all.at(code).at("a", default: 0) == 1
  let dashed(code, fill, thickness, paint) = {
    let lines = all.at(code).at("l", default: ())
    let all-runs = if pole != none { lines.map(p => runs(p.map(flat))).join(default: ()) } else {
      spans.map(d => lines.map(p => runs(moved(p, d)))).join().join(default: ())
    }
    for run in all-runs {
      let kept = thinned(run)
      if kept.len() >= 2 {
        let path = (curve.move(kept.first()), ..kept.slice(1).map(curve.line))
        if fill != none { place(curve(stroke: (paint: fill, thickness: thickness * 3, cap: "round"), ..path)) }
        place(curve(stroke: (paint: paint, thickness: thickness, dash: "dashed"), ..path))
      }
    }
  }
  (coarse: coarse, outline: outline, drawn-of: drawn-of, others: others, approximate: approximate, dashed: dashed)
}

// The towns on the page, their circles and icons, their names wanted: (marks, most-valued,
// bubble-r, bubbles: the proportional circles, glyphs: the icons, drawable, wanted: the names to
// place, the towns' first)
#let town-labels(m) = {
  let (towns, town-icons, values, valued, draw-icon, page, quiet, number-of, numbered, lang, ..) = m
  let marks = towns.map(t => page((t.city.x, t.city.y)))
  // Proportional circles: the largest value's 11pt its radius, each other's area as
  // its value (its radius as the root of its share), never smaller than a dot
  let most-valued = if values.len() == 0 { none } else { calc.max(..values.values()) }
  let value-of(t) = { let found = valued.find(c => c.city == t.city); if found == none { none } else { found.value } }
  let bubble-r(v) = calc.max(dot, 11pt * calc.sqrt(v / most-valued))
  let bubbles = towns.enumerate().filter(((_, t)) => t.name != none and value-of(t) != none).map(((i, t)) => (
    index: i, at: marks.at(i), r: bubble-r(value-of(t)),
  ))
  // Icons: drawn by the icons' function at their place instead of its dot (one it has no icon
  // for: its dot, the word kept for the app to tell); names keep clear of them
  let glyphs = towns.enumerate().map(((i, t)) => {
    let spec = town-icons.at(i, default: none)
    if spec == none or draw-icon == none { none } else { draw-icon(spec.word, size: icon-size) }
  })
  let drawable = glyphs.map(g => g != none and measure(g).width > 0pt)
  let wanted = ()
  for (i, t) in towns.enumerate() {
    if t.name == none or quiet("cities", t.name) { continue }
    let mark = bubbles.find(b => b.index == i)
    wanted.push((at: marks.at(i), dot: true, mark: if drawable.at(i) { icon-size / 2 + 0.5pt } else if mark == none { dot } else { calc.max(dot, mark.r) },
      marked: number-of("cities", t.name) != none,
      body: { let n = number-of("cities", t.name); if n != none { numbered(n, "cities") } else {
        text(8pt, weight: if t.city.cap { "bold" } else { "regular" }, label-of(t.name, t.city, lang)) } }))
  }
  (marks: marks, most-valued: most-valued, bubble-r: bubble-r, bubbles: bubbles, glyphs: glyphs,
    drawable: drawable, wanted: wanted)
}

// The names of the regions, reliefs, waters and rivers asked wanted: (wanted, circles-at: the
// circles round regions too small to see, rings-at: the rings at waters too small, small-water)
#let area-labels(m) = {
  let (areas, lands, seas, lines, wanted, quiet, number-of, numbered, lang, page, place-of, river-place, near-frame, k, unit, ..) = m
  // (`yields`: a name left out where its least covering spot would lie over another name,
  // never laid on it: a relief's, a river's, a sea's, whose place is seen without it; over a
  // line or a dot as ever; a city's, a region's, a country's asked always written)
  // (`kind`: its places' numbers, `numbers`', in place of their names: never left out)
  let named(items, find, style, kind, yields: false) = items.map(it => (it, find(it), number-of(kind, it.name))).filter(((_, p, _)) => p != none).map(((it, p, n)) => (
    at: page(p), dot: false, yields: yields and n == none, marked: n != none,
    body: if n != none { numbered(n, kind) } else { style(label-of(it.name, it.at("item", default: none), lang)) },
  ))
  // A region asked too small to see at this scale (Hawaii beside the United States, an
  // island far from its country): a circle around it, its name beside the circle
  let circled(a) = {
    let largest = region(a).r.first()  // its largest part (an archipelago's main island)
    let b = (calc.min(..largest.map(p => p.at(0))), calc.min(..largest.map(p => p.at(1))),
             calc.max(..largest.map(p => p.at(0))), calc.max(..largest.map(p => p.at(1))))
    if near-frame(b) and calc.max((b.at(2) - b.at(0)) * k * unit, (b.at(3) - b.at(1)) * unit) < 10pt {
      page(((b.at(0) + b.at(2)) / 2, (b.at(1) + b.at(3)) / 2))
    } else { none }
  }
  let circles-at = areas.map(circled).filter(c => c != none)
  for a in areas.filter(a => not quiet("regions", a.name)) {
    let c = circled(a)
    if c != none {
      let n = number-of("regions", a.name)
      wanted.push((at: c, dot: true, mark: circle-size, crowd: true, body: if n != none { numbered(n, "regions") } else { text(7.5pt, fill: luma(40), label-of(a.name, region(a), lang)) }))
    } else {
      wanted += named(((name: a.name, item: region(a), at: a.at),), a => place-of(a.item), n => text(7.5pt, fill: luma(40), n), "regions")
    }
  }
  wanted += named(lands.filter(l => not quiet("reliefs", l.name)), l => place-of(l.item), n => text(8pt, style: "italic", fill: rgb("#6b4a1f"), n), "reliefs", yields: true)
  // A water too small to see at this scale (a strait, a canal, a lake on a world map: less
  // than 10pt across), or a point (a passage the atlas has no area for): a ring at its place,
  // its name beside it, further off if need be, a line leading to it
  let small-water(item) = item.r.len() == 0 or calc.max((item.b.at(2) - item.b.at(0)) * k * unit, (item.b.at(3) - item.b.at(1)) * unit) < 10pt
  let sea-places = seas.map(w => (w, place-of(w.item))).filter(((_, p)) => p != none)
  let rings-at = sea-places.filter(((w, _)) => small-water(w.item)).map(((_, p)) => page(p))
  wanted += sea-places.filter(((w, _)) => not quiet("waters", w.name)).map(((w, p)) => {
    let small = small-water(w.item)
    // (a water too small to see: its ring's name always written, the ring alone names nothing)
    let n = number-of("waters", w.name)
    (at: page(p), dot: small, mark: if small { ring-size } else { dot }, crowd: small, yields: not small and n == none, marked: n != none,
      body: if n != none { numbered(n, "waters") } else { text(8pt, style: "italic", fill: rgb("#1f5a8f"), label-of(w.name, w.item, lang)) })
  })
  wanted += named(lines.filter(l => not quiet("rivers", l.name)), l => river-place(l.item), n => text(7.5pt, style: "italic", fill: rgb("#1f5a8f"), n), "rivers", yields: true)
  (wanted: wanted, circles-at: circles-at, rings-at: rings-at, small-water: small-water)
}

// Flows: a curved arrow each, from its start to its end (shortened by a dot), drawn where
// its middle is seen; as wide as its value ranks among theirs (the least the thinnest, the
// largest the widest: told apart at a glance); never shorter than its arrowhead's reach
#let flow-curves(m) = {
  let (arrows, trips, kinds, ink, pole, page, px, py, seen-x, ..) = m
  let flowing = arrows.filter(f => f.value != none).map(f => f.value)
  let (least, most) = if flowing.len() == 0 { (none, none) } else { (calc.min(..flowing), calc.max(..flowing)) }
  let shortest = 22pt
  let curves = arrows.map(f => {
    let (ax, ay) = f.from.at
    let (bx, by) = (ax + east(f.to.at.at(0) - ax), f.to.at.at(1))
    let d = seen-x((ax + bx) / 2) - (ax + bx) / 2
    let (a, b) = if pole != none { (page(f.from.at), page(f.to.at)) } else { ((px(ax + d), py(ay)), (px(bx + d), py(by))) }
    let (dx, dy) = (b.at(0) - a.at(0), b.at(1) - a.at(1))
    let length = calc.sqrt(calc.pow(dx / 1pt, 2) + calc.pow(dy / 1pt, 2)) * 1pt
    let (ux, uy) = if length > 0pt { (dx / length, dy / length) } else { (1, 0) }
    // Too short to see (neighbours on a world map): lengthened both ways along it
    if length < shortest {
      let (mx, my) = (a.at(0) + dx / 2, a.at(1) + dy / 2)
      (a, b) = ((mx - ux * shortest / 2, my - uy * shortest / 2), (mx + ux * shortest / 2, my + uy * shortest / 2))
      (dx, dy, length) = (ux * shortest, uy * shortest, shortest)
    }
    // Bent to its left by a sixth of its length
    let c = (a.at(0) + dx / 2 + uy * length / 6, a.at(1) + dy / 2 - ux * length / 6)
    let width = if f.value == none or least == none { 2pt } else if most == least { 3pt } else {
      1.5pt + 4pt * (f.value - least) / (most - least)
    }
    let colour = ink(trips.len() + kinds.position(k => k == f.kind))
    // A city's end short of its dot
    let (ga, gb) = (if f.from.places.len() == 1 and f.from.places.first().kind == "city" { dot + 1.5pt } else { 1pt },
      if f.to.places.len() == 1 and f.to.places.first().kind == "city" { dot + 1pt } else { 1pt })
    (a: a, b: b, c: c, width: width, colour: colour, label: f.label, gaps: (ga, gb), length: length)
  })
  curves
}

// The flows' names wanted, and those of the regions several places make: (wanted, flow-zones:
// those regions, each its places and its flow's colour)
#let flow-labels(m) = {
  let (arrows, curves, wanted, page, ..) = m
  // A long name (a region's, a flow's) on two lines: a world map is narrow for it
  let wrapped(body) = {
    let wide = measure(body).width
    if wide <= 75pt { body } else { box(width: wide / 2 + 12pt, align(center, text(hyphenate: false, body))) }
  }
  wanted += curves.filter(c => c.label != none).map(c => (
    at: ((c.a.at(0) + 2 * c.c.at(0) + c.b.at(0)) / 4, (c.a.at(1) + 2 * c.c.at(1) + c.b.at(1)) / 4),
    dot: false, body: wrapped(text(7.5pt, weight: "bold", fill: c.colour.darken(25%), c.label)),
  ))
  // A region several places make: tinted in its flow's colour, named at its places' middle,
  // each weighed by its size (a country's main part; another place a little)
  let zones = ()
  for (f, c) in arrows.zip(curves) {
    for s in (f.from, f.to).filter(s => s.name != none) {
      if zones.any(z => z.name == s.name) { continue }
      let points = unwrapped(s.places.map(p => p.xy))
      let weights = s.places.map(p => if p.kind == "country" { size(p.f) } else { 0 } + 1)
      let total = weights.sum()
      let (x, y) = range(2).map(e => points.zip(weights).map(((q, w)) => q.at(e) * w).sum() / total)
      zones.push((name: s.name, places: s.places, colour: c.colour))
      wanted.push((at: page((x, y)), dot: false, body: wrapped(text(7.5pt, weight: "bold", fill: c.colour.darken(35%), s.name))))
    }
  }
  (wanted: wanted, flow-zones: zones)
}

// The names of the places routes and flows pass wanted: (wanted, rings-at, ticks: the capes'
// dots)
#let passed-labels(m, cities, waters, reliefs) = {
  let (regions, towns, trips, arrows, rings-at, wanted, inside, seen-x, page, small-water, lang, ..) = m
  // The places routes and flows pass, named when they aren't already (a city by its dot):
  // a cape, a canal, a sea or strait where the way goes, a country or a part of the world
  let said = cities + regions + waters + reliefs + towns.map(t => t.name)
  // (each with the point it is named nearest: a sea between two places, halfway from one to
  // the other; else where the way meets it)
  let passed = trips.map(t => {
    let at = if t.by == "sea" { t.at } else { t.stops.map(p => p.xy) }
    t.stops.zip(at).enumerate().map(((i, (p, a))) => {
      let (before, after) = (at.at(i - 1, default: none), at.at(i + 1, default: none))
      let toward = if i == 0 or before == none or after == none or a == none { a } else {
        (before.at(0) + east(after.at(0) - before.at(0)) / 2, (before.at(1) + after.at(1)) / 2)
      }
      (p, a, toward)
    })
  }).join(default: ())
  // (a flow's end: named where its arrow leaves or comes)
  passed += arrows.map(f => (f.from, f.to).filter(e => e.places.len() == 1).map(e => (e.places.first(), e.at, e.at))).join(default: ())
  let water-style(n) = text(7.5pt, style: "italic", fill: rgb("#1f5a8f"), n)
  let ticks = ()  // a cape's small dot
  for (p, at, toward) in passed {
    if p.kind == "city" or p.name in said or at == none { continue }
    said.push(p.name)
    // (a sea or an ocean named on itself: its own place nearest that point, in the frame; a
    // strait's is the strait)
    // (a continent or a mountain range: its spot nearest where the way or the arrow meets it,
    // Europe's south-west for an arrow from it to West Africa, not Russia's middle)
    let (x, y) = if p.kind == "relief" and p.at("spots", default: ()).len() > 1 {
      p.spots.sorted(key: q => far(q, toward)).first()
    } else if p.kind in ("country", "relief") { p.xy } else if p.kind == "water" {
      let spots = p.spots.map(((sx, sy)) => (toward.at(0) + east(sx - toward.at(0)), sy))
      let seen = spots.filter(((sx, sy)) => inside((seen-x(sx), sy)))
      (if seen.len() > 0 { seen } else { (at,) }).sorted(key: q => far(q, toward)).first()
    } else { at }
    let style = if p.kind in ("country", "relief") { n => text(7.5pt, fill: luma(40), n) } else { water-style }
    // (a strait or a canal too small to see: a ring at its place, as waters' are, its name
    // beside it, not over the way)
    let small = p.kind == "canal" or (p.kind == "water" and small-water((r: p.rings, b: bounds(p.rings))))
    if small { rings-at.push(page((x, y))) }
    wanted.push((at: page((x, y)), dot: p.kind == "cape" or small, mark: if small { ring-size } else { dot }, crowd: small,
      body: style(label-of(p.name, p.at("item", default: none), lang))))
    if p.kind == "cape" { ticks.push(page((x, y))) }
  }
  (wanted: wanted, rings-at: rings-at, ticks: ticks)
}

// The countries' names (a map of several countries: Southern Africa's; asked with
// `labels: (countries: true)`, the grouped ones too): (name, code, asked) each
#let countries-to-name(m, countries, names) = {
  let (shown-by, shown, sets, zone-sets, past, as-country, quiet, number-of, cy, h, left, right, ..) = m
  let all = (m.states)()
  let to-name = if names == false { () } else {
    // (a part of the world: each of its countries by its own name)
    // (each with whether it was asked by itself: a country listed alone, or every one with
    // `labels: (countries: true)`, named even too small for its name, beside it with a line; one of a part
    // of the world only where its name fits on its land)
    let listed = countries.zip(shown-by).map(((n, codes)) => if codes.len() == 1 { ((n, codes.first()),) } else {
      // (by its English name: written in the page's language, label-of)
      codes.map(c => (name-in(all.at(c), "en"), c, names == true))
    }).join(default: ()).map(t => if t.len() == 2 { (..t, true) } else { t })
    if names == true {
      // (the shorter of the description's name and the atlas's: "France", not a past year's
      // official "Troisième République française"; "Tchéquie", not "République tchèque")
      listed += sets.map(g => g.countries.zip(g.names).filter(((c, _)) => c not in g.ruled and c not in shown)
        .map(((c, n)) => ((n, all.at(c).n.first(default: n)).sorted(key: m => m.len()).first(), c, true))).join(default: ())
      listed += zone-sets.map(z => z.countries).join(default: ()).filter(c => c not in shown).map(c => (if past { all.at(c).n.first() } else { name-in(all.at(c), "en") }, c, true))
      // (no country asked, grouped or in a zone, a map framed on a part of the world or a past
      // year's: the states within the frame, each where its name fits, as a part of the world's)
      if shown.len() == 0 and sets.len() == 0 and zone-sets.len() == 0 {
        let (y0, y1) = (cy - h / 2, cy + h / 2)
        listed += all.pairs().filter(((c, x)) => "f" in x and x.n.len() > 0 and x.f.at(0) < right and x.f.at(2) > left and x.f.at(1) < y1 and x.f.at(3) > y0)
          .map(((c, x)) => (if past { x.n.first() } else { name-in(x, "en") }, c, false))
      }
    }
    // (`auto`: the countries asked, two or more, a part of the world counting its own)
    // (a country asked marked named by its mark whatever: an exercise's map of one country)
    if names == auto and shown-by.join(default: ()).dedup().len() < 2 { listed.filter(((n, _, asked)) => asked and number-of("countries", n) != none) } else { listed.dedup(key: ((_, c, _)) => c) }
  }
  // (a region asked that the atlas has as a country, shown as one: named as any region asked,
  // whatever the countries' names, unless the regions' are not written)
  let to-name = (to-name + as-country.filter(n => not quiet("regions", n)).map(n => (n, country-code(n), true)))
    .dedup(key: ((_, c, _)) => c)
  to-name
}

// The countries' names wanted: on their land, else beside it with a line
#let country-labels(m, to-name) = {
  let (wanted, past, pole, page, bw, bh, left, right, cy, h, k, unit, outline, quiet, number-of, numbered, lang, ..) = m
  let all = (m.states)()
  if to-name.len() > 0 {
    for (name, code, asked) in to-name {
      if asked and quiet("countries", name) { continue }
      let c = all.at(code)
      let number = if asked { number-of("countries", name) }
      let name = label-of(name, c, lang)
      // (a past state's name, as Wikidata's French writes it, "royaume de Saxe": on the map
      // with a capital, as every name there)
      let name = if past and name.len() > 0 { let cs = name.clusters(); upper(cs.first()) + cs.slice(1).join(default: "") } else { name }
      // (its name's point: atlas.cbor's, a past state's alike; ways.cbor, three times larger, read
      // only for routes and flows)
      let at = if "at" in c { c.at } else {
        ((c.f.at(0) + c.f.at(2)) / 2, (c.f.at(1) + c.f.at(3)) / 2)
      }
      // (its place out of the frame, a frame cut on another place or a map centred on a pole:
      // named at the middle of its part the frame holds when that is its land, a sprawling
      // empire cut to the others; else not named, as a city out of it; its name moved in would
      // name another land)
      let (ax, ay) = page(at)
      if ax < 0pt or ax > bw or ay < 0pt or ay > bh {
        if pole != none { continue }
        let (x0, y0) = (calc.max(c.f.at(0), left), calc.max(c.f.at(1), cy - h / 2))
        let (x1, y1) = (calc.min(c.f.at(2), right), calc.min(c.f.at(3), cy + h / 2))
        if x0 >= x1 or y0 >= y1 { continue }
        at = ((x0 + x1) / 2, (y0 + y1) / 2)
        // (on its largest land: an island of it there, Elba on a map of Corsica, would name it
        // in the frame's corner)
        let surface(r) = calc.abs(r.enumerate().map(((i, (x, y))) => { let (u, v) = r.at(i - 1); u * y - x * v }).sum())
        if not on-land(c.r.sorted(key: r => -surface(r)).first(), at) { continue }
      }
      let (tl, br) = (page((c.f.at(0), c.f.at(3))), page((c.f.at(2), c.f.at(1))))
      // (on its land, on two lines if one is too long for it, else beside it with a line: too
      // small for its name)
      let words = name.split(" ")
      let bodies = (if number != none { numbered(number, "countries") } else { text(7pt, fill: luma(55), name) },)
      if words.len() > 1 and number == none {
        let cut = range(1, words.len()).sorted(key: i => calc.abs(words.slice(0, i).join(" ").len() - words.slice(i).join(" ").len())).first()
        bodies.push(text(7pt, fill: luma(55), {
          set par(leading: 0.3em)
          align(center, words.slice(0, cut).join(" ") + linebreak() + words.slice(cut).join(" "))
        }))
      }
      // A country not asked by itself (one of a part of the world): named only where its name
      // fits, on one line or two, within its main part's box at the map's scale (Niue,
      // Pitcairn, the Vatican on a world map: none), then on its land (the placing's probes,
      // its outline as drawn)
      if not asked and pole == none {
        let (pw, ph) = ((c.f.at(2) - c.f.at(0)) * k * unit, (c.f.at(3) - c.f.at(1)) * unit)
        bodies = bodies.filter(body => { let m = measure(body); m.width <= pw and m.height <= ph })
      }
      for body in bodies {
        wanted.push((at: page(at), dot: false, optional: true, country: code, within: if pole == none { (..tl, ..br) } else { none },
          land: if pole == none { if asked { c.r } else { outline(code) } } else { none }, body: body,
          chosen: not asked))
      }
      if asked { wanted.push((at: page(at), dot: false, country: code, far: true, body: if number != none { numbered(number, "countries") } else { text(7pt, fill: luma(55), name) })) }
    }
  }
  wanted
}

// A name's spots in their order, and how many are near its place (`near`; the others further
// off, a line leading to it). Labels: cities beside their dot (right, left, above, below); the
// others on their place (on it, above, below, right, left): the first that stays in the frame
// and on no other label or dot
#let label-tries(want, x, y, lw, lh, rad, crowd) = {
  let tries = if want.dot {
    ((x + rad + gap, y - lh / 2), (x - rad - gap - lw, y - lh / 2),
     (x - lw / 2, y - rad - gap - lh), (x - lw / 2, y + rad + gap))
  } else if want.at("far", default: false) {
    // (a country too small for its name: beside it, further each time, a line to it)
    let out = ()
    for d in (1.2, 2, 3) {
      for (ex, ey) in ((1, 0), (-1, 0), (0, -1), (0, 1), (1, -1), (-1, -1), (1, 1), (-1, 1)) {
        out.push((x + ex * (d * lh + lw / 2) - lw / 2, y + ey * d * lh * 1.5 - lh / 2))
      }
    }
    out
  } else if want.at("land", default: none) != none {
    // (a country's name: on its inmost point, else moved about it, nearest first)
    let around = ()
    for dy in (0, -1, 1, -2, 2) {
      for dx in (0, -0.5, 0.5, -1, 1) { around.push((dx, dy)) }
    }
    around.sorted(key: ((dx, dy)) => calc.abs(dx) * 2 + calc.abs(dy)).map(((dx, dy)) => (x - lw / 2 + dx * lw / 2, y - lh / 2 + dy * lh))
  } else {
    ((x - lw / 2, y - lh / 2), (x - lw / 2, y - lh * 1.6), (x - lw / 2, y + lh * 0.6),
     (x + gap, y - lh / 2), (x - gap - lw, y - lh / 2))
  }
  // With routes and flows, more names near each other: the corners around, then further,
  // then further still in eight directions, a thin line then leading to the place
  let near = if want.at("far", default: false) { 0 } else { tries.len() }
  if crowd and not want.at("far", default: false) {
    let (r, l) = (x + rad + gap, x - rad - gap - lw)
    let (above, below) = (y - rad - gap - lh, y + rad + gap)
    tries += ((r, above), (r, below), (l, above), (l, below), (x - lw / 2, above - lh), (x - lw / 2, below + lh),
      (r + lw / 2, y - lh / 2), (l - lw / 2, y - lh / 2))
    near = tries.len()
  }
  // Every map: none of those clear (names of places close together, a dot on the frame's
  // edge), further off in eight directions, a little further each time, a thin line then
  // leading to the place
  // (a country's name the map chose, one of a part of the world: on its land or not at all)
  // (a mark, an exercise's question, never left out: looked for further, a line to its place)
  for f in if want.at("chosen", default: false) { () } else if want.at("marked", default: false) { (1.6, 2.5, 3.6, 5, 6.5) } else { (1.6, 2.5, 3.6) } {
    for (ex, ey) in ((1, 0), (-1, 0), (0, -1), (0, 1), (1, -1), (-1, -1), (1, 1), (-1, 1)) {
      tries.push((x + ex * (f * lh + lw / 2) - lw / 2, y + ey * f * lh - lh / 2))
    }
  }
  (tries, near)
}

// The names placed, each at its first spot clear of the other names, the dots, the strokes and
// the frame, else where it covers least: (placed: each its spot, body, the point its line leads
// to if any, its size; traced-at: the lines by their points on the page)
#let place-names(m, labels) = {
  let (wanted, marks, drawable, traced, curves, rings-at, circles-at, moving, bw, bh, unit, cx, cy, w, h, k, spans,
    shape-page, curved, ..) = m
  let placed = ()
  let taken = ()
  // The flows' arrows: boxes along them, no name on them; the icons and the lines too
  let strokes = ()
  for (i, q) in marks.enumerate().filter(((i, _)) => drawable.at(i)) {
    strokes.push((q.at(0) - icon-size / 2, q.at(1) - icon-size / 2, icon-size, icon-size))
  }
  let traced-at = traced.map(l => shape-page(curved(l.at, closed: false)))
  for (l, pts) in traced.zip(traced-at) {
    let r = line-styles.at(l.style).thickness / 2 + 1pt
    for (a, b) in pts.windows(2) {
      let n = calc.max(1, calc.ceil((calc.abs(b.at(0) - a.at(0)) + calc.abs(b.at(1) - a.at(1))) / 4pt))
      for j in range(n + 1) {
        let (x, y) = (a.at(0) + (b.at(0) - a.at(0)) * j / n, a.at(1) + (b.at(1) - a.at(1)) * j / n)
        strokes.push((x - r, y - r, 2 * r, 2 * r))
      }
    }
  }
  for c in curves {
    let n = calc.max(2, calc.ceil(c.length / 4pt))
    for j in range(n + 1) {
      let t = j / n
      let (x, y) = range(2).map(e => calc.pow(1 - t, 2) * c.a.at(e) + 2 * (1 - t) * t * c.c.at(e) + t * t * c.b.at(e))
      let r = c.width / 2 + 1pt
      strokes.push((x - r, y - r, 2 * r, 2 * r))
    }
  }
  let overlap((ax, ay, aw, ah), (bx, by, bw2, bh2)) = (
    calc.max(0pt, calc.min(ax + aw, bx + bw2) - calc.max(ax, bx)) / 1pt * calc.max(0pt, calc.min(ay + ah, by + bh2) - calc.max(ay, by)) / 1pt
  )
  // A grid over the page, its cells' boxes by their indices: a name tried against the names,
  // dots and strokes near it only, not every one of the map's (a few hundred cities: each name
  // a few dozen tries, each against them all, half a minute)
  let cell = 30pt
  let cell-keys((bx, by, bw2, bh2)) = {
    let (i0, i1) = (calc.floor(bx / cell), calc.floor((bx + bw2) / cell))
    let (j0, j1) = (calc.floor(by / cell), calc.floor((by + bh2) / cell))
    range(i0, i1 + 1).map(i => range(j0, j1 + 1).map(j => str(i) + "," + str(j))).join()
  }
  let gridded(boxes) = {
    let g = (:)
    for (n, b) in boxes.enumerate() {
      for key in cell-keys(b) { g.insert(key, g.at(key, default: ()) + (n,)) }
    }
    g
  }
  let near-in(g, b) = cell-keys(b).map(key => g.at(key, default: ())).join(default: ()).dedup().sorted()
  let mark-boxes = marks.map(((mx, my)) => (mx - dot, my - dot, 2 * dot, 2 * dot))
  let mark-grid = gridded(mark-boxes)
  let stroke-grid = gridded(strokes)
  let taken-grid = (:)
  let countries-named = ()
  // A map of many names (more than `label-cap` places to name): a name that needs a line to
  // its place (none clear beside it) left out, the map's other names readable
  let label-cap = 60
  let crowded = (wanted.filter(w => "country" not in w).len() + wanted.filter(w => "country" in w).map(w => w.country).dedup().len()) > label-cap
  if labels {
    for (i, want) in wanted.enumerate() {
      // (a country named already, at a larger size or on its land)
      if want.at("country", default: none) in countries-named { continue }
      let (x, y) = want.at
      let size = measure(want.body)
      let (lw, lh) = (size.width, size.height)
      // (a dot's or a ring's size; a ring's name, with routes and flows, may go further)
      let rad = want.at("mark", default: dot)
      let crowd = moving or want.at("marked", default: false) or want.at("crowd", default: false)
      let (tries, near) = label-tries(want, x, y, lw, lh, rad, crowd)
      let inside-frame((ax, ay)) = ax >= 1pt and ay >= 1pt and ax + lw <= bw - 1pt and ay + lh <= bh - 1pt
      let apart((ax, ay), (bx, by, bw2, bh2)) = ax + lw <= bx or bx + bw2 <= ax or ay + lh <= by or by + bh2 <= ay
      // (with routes and flows, names a little apart: two side by side read as one)
      let room = if moving { 2pt } else { 0pt }
      let apart-name((ax, ay), (bx, by, bw2, bh2)) = apart((ax, ay), (bx - room, by - room / 2, bw2 + 2 * room, bh2 + room))
      // A name further off: its line to its place over no other name
      let lead((ax, ay)) = {
        let to = (calc.max(ax, calc.min(x, ax + lw)), calc.max(ay, calc.min(y, ay + lh)))
        let n = calc.max(2, calc.ceil(calc.abs(to.at(0) - x) / 2pt + calc.abs(to.at(1) - y) / 2pt))
        let (lx, ly) = (calc.min(x, to.at(0)), calc.min(y, to.at(1)))
        let crossed = near-in(taken-grid, (lx, ly, calc.abs(to.at(0) - x), calc.abs(to.at(1) - y))).map(m => taken.at(m))
        range(n).map(j => (x + (to.at(0) - x) * j / n, y + (to.at(1) - y) * j / n)).all(((qx, qy)) =>
          crossed.all(((bx, by, bw2, bh2)) => qx < bx or qx > bx + bw2 or qy < by or qy > by + bh2))
      }
      // A name further off read as its own place's: nearer it than any other dot, ring or circle
      let reach((ax, ay), (qx, qy)) = calc.max(ax - qx, qx - ax - lw, 0pt) + calc.max(ay - qy, qy - ay - lh, 0pt)
      let others-at = rings-at.filter(q => q != (x, y)) + circles-at.filter(q => q != (x, y))
      let own((ax, ay)) = {
        let r = reach((ax, ay), (x, y))
        // (the dots nearer than its own place: within r of it)
        let near-dots = near-in(mark-grid, (ax - r, ay - r, lw + 2 * r, lh + 2 * r)).filter(m => not (want.dot and m == i))
        (near-dots.map(m => marks.at(m)) + others-at).all(q => reach((ax, ay), q) > r)
      }
      let clear(j) = {
        let (ax, ay) = tries.at(j)
        (
          inside-frame((ax, ay))
            and near-in(taken-grid, (ax - room, ay - room, lw + 2 * room, lh + 2 * room)).all(m => apart-name((ax, ay), taken.at(m)))
            and near-in(mark-grid, (ax, ay, lw, lh)).all(m => {
              let (mx, my) = marks.at(m)
              (want.dot and m == i) or mx + dot <= ax or ax + lw <= mx - dot or my + dot <= ay or ay + lh <= my - dot
            })
            and near-in(stroke-grid, (ax, ay, lw, lh)).all(m => apart((ax, ay), strokes.at(m)))
            and rings-at.all(((qx, qy)) => (qx == x and qy == y) or qx + ring-size <= ax or ax + lw <= qx - ring-size
              or qy + ring-size <= ay or ay + lh <= qy - ring-size)
            and circles-at.all(((qx, qy)) => (qx == x and qy == y) or qx + circle-size <= ax or ax + lw <= qx - circle-size
              or qy + circle-size <= ay or ay + lh <= qy - circle-size)
            and (j < near or (lead((ax, ay)) and own((ax, ay))))
            and (want.at("within", default: none) == none or {
              let (x0, y0, x1, y1) = want.within
              ax >= x0 and ay >= y0 and ax + lw <= x1 and ay + lh <= y1
            })
            // (a country's name on its land: its corners and its sides' middles within it)
            and (want.at("land", default: none) == none or {
              let back((qx, qy)) = (((qx / unit) + cx - w / 2) / k, cy + h / 2 - qy / unit)
              let probes = ((ax, ay), (ax + lw / 2, ay), (ax + lw, ay), (ax, ay + lh), (ax + lw / 2, ay + lh), (ax + lw, ay + lh))
              // (on a frame across the 180th meridian, the land seen a turn east or west)
              probes.map(back).all(((qx, qy)) => spans.any(d => want.land.any(r => on-land(r, (qx - d, qy)))))
            })
        )
      }
      // A city or a ring whose place the frame leaves out: not named (its name, moved in, would
      // name another place)
      if want.dot and (x < 0pt or x > bw or y < 0pt or y > bh) { continue }
      let k = range(tries.len()).find(clear)
      // A name that may be left out (a country's): only where it is clear
      if k == none and want.at("optional", default: false) { continue }
      // (a crowded map: a name its line would lead to, left out)
      if crowded and (k == none or k >= near) { continue }
      if want.at("country", default: none) != none { countries-named.push(want.country) }
      // Never cut by the frame: moved in
      let within((ax, ay)) = (calc.max(1pt, calc.min(ax, bw - 1pt - lw)), calc.max(1pt, calc.min(ay, bh - 1pt - lh)))
      // None clear (a country's name beside it too: every country shown named): the spot where
      // it covers least (another name or a dot far worse than an arrow or a way), the nearer the
      // better; one the frame doesn't cut first (a spot moved in lands on its neighbours: the
      // West's cities stacked on the frame's edge)
      if k == none {
        // (a name or a dot covered far worse than an arrow, a few points further worse still)
        let spots = rings-at.map(((mx, my)) => (mx - ring-size, my - ring-size, 2 * ring-size, 2 * ring-size))
        spots += circles-at.filter(q => q != (x, y)).map(((mx, my)) => (mx - circle-size, my - circle-size, 2 * circle-size, 2 * circle-size))
        let cost(j) = {
          let (ax, ay) = within(tries.at(j))
          let here = (ax, ay, lw, lh)
          let near = (near-in(taken-grid, here).map(m => taken.at(m)) + near-in(mark-grid, here).map(m => mark-boxes.at(m)) + spots)
          (20 * near.map(o => overlap(here, o)).sum(default: 0) + near-in(stroke-grid, here).map(m => overlap(here, strokes.at(m))).sum(default: 0)
            + 8 * (calc.abs(ax + lw / 2 - x) / 1pt + calc.abs(ay + lh / 2 - y) / 1pt)
            + if own((ax, ay)) { 0 } else { 400 })
        }
        let whole = range(tries.len()).filter(j => inside-frame(tries.at(j)))
        // (each spot's cost worked out once: a sort by key works it out at each comparison)
        let costed = (if whole.len() > 0 { whole } else { range(tries.len()) }).map(j => (cost(j), j))
        k = costed.sorted(key: c => c.at(0)).first().at(1)
        // (a relief's, a river's, a sea's name over another name there: left out)
        if want.at("yields", default: false) {
          let (ax, ay) = within(tries.at(k))
          let here = (ax, ay, lw, lh)
          if near-in(taken-grid, here).any(m => overlap(here, taken.at(m)) > 0) { continue }
        }
      }
      let at = within(tries.at(if k == none { 0 } else { k }))
      taken.push((at.at(0), at.at(1), lw, lh))
      for key in cell-keys(taken.last()) { taken-grid.insert(key, taken-grid.at(key, default: ()) + (taken.len() - 1,)) }
      // (a thin line to its place when it stands off it: beyond its near spots, or further
      // than beside its dot)
      let off = k != none and (k >= near or reach(at, (x, y)) > rad + 2 * gap + 1pt)
      placed.push((at, want.body, if off { (x, y) } else { none }, (lw, lh)))
    }
  }
  (placed: placed, traced-at: traced-at)
}

// The tints and colours drawn: (tints: the reliefs', water, tint: a group's, zone-ink and
// zone-tint: a zone's)
#let map-styles(m, hatch) = {
  let (area-colours, group-colours, sets, groups-n, ..) = m
  let tints = (
    mountain: rgb(150, 100, 50, 90), plateau: rgb(190, 150, 90, 80), desert: rgb(235, 200, 110, 130),
    plain: rgb(120, 180, 90, 80), land: rgb(240, 190, 90, 90),
  )
  let water = rgb("#e8f1f8")
  // (a group's: i its place among the groups, its colour group-colours')
  // (a shade's, after the groups: its class's)
  let tint(i) = if i >= groups-n { sets.at(i).shade } else if hatch { hatched(group-colours.at(i)) } else { palette.at(group-colours.at(i)).lighten(35%) }
  // A zone's colours: its own asked, else those the groups leave, the blues and purple first
  // (an orange zone would read as a relief's tint): area-colours'
  let zone-colours = area-colours.slice(groups-n)
  let zone-ink(i) = if hatch { black } else { palette.at(zone-colours.at(i)).darken(20%) }
  let zone-tint(i) = if hatch { hatched(zone-colours.at(i), background: none) } else {
    palette.at(zone-colours.at(i)).transparentize(60%)
  }
  (tints: tints, water: water, tint: tint, zone-ink: zone-ink, zone-tint: zone-tint)
}

// The shapes from the back: the seas, a past year's land, the countries around grey, those
// shown white, each group's in its colour
#let draw-land(m) = {
  let (seas, past, coarse, others, shown, sets, ring, near-frame, drawn-of, approximate, dashed, tint, ..) = m
  let atlas = atlas-of()
  let all = (m.states)()
  for w in seas {
    let cut = meridian-sides(w.item.r)
    for points in w.item.r { ring(points, rgb("#b5d2ec"), none, cut: cut) }
  }
  // A past year: today's land under its states, grey, unoutlined (a land its sources leave
  // to no state, the Gold Coast's inland in 1900, drawn as land, never as the sea)
  if past {
    let today = if coarse { unpacked-outlines(cbor("coarse.cbor")) } else { (:) }
    for (code, c) in atlas.countries.pairs().filter(((_, c)) => "t" not in c and near-frame(c.b)) {
      let rings = today.at(code, default: c.r)
      let cut = meridian-sides(rings)
      for points in rings { ring(points, luma(228), none, b: c.b, cut: cut) }
    }
  }
  for (code, c) in others.map(code => (code, all.at(code))) {
    let rings = drawn-of(code)
    let cut = meridian-sides(rings)
    for points in rings { ring(points, luma(228), 0.4pt + luma(160), b: c.b, cut: cut) }
    if approximate(code) { dashed(code, luma(228), 0.4pt, luma(160)) }
  }
  for code in shown {
    let rings = drawn-of(code)
    let cut = meridian-sides(rings)
    for points in rings { ring(points, white, none, b: all.at(code).b, cut: cut) }
  }
  // Each group's countries in its colour, their borders seen
  for (i, g) in sets.enumerate() {
    for code in g.countries {
      let rings = drawn-of(code)
      let cut = meridian-sides(rings)
      for points in rings { ring(points, tint(i), 0.4pt + luma(110), b: all.at(code).b, cut: cut) }
      if approximate(code) { dashed(code, tint(i), 0.4pt, luma(110)) }
    }
  }
}

// The regions asked coloured, their level's others outlined (a région among the régions)
#let draw-regions(m) = {
  let (areas, group-areas, near-frame, ring, tint, ..) = m
  for (code, level) in (areas + group-areas).map(a => (a.at.code, a.at.level)).dedup() {
    let file = regions-file(code)
    let picked = areas.filter(a => a.at.code == code and a.at.level == level).map(a => a.at.index)
    let in-group = group-areas.filter(a => a.at.code == code and a.at.level == level)
    for (i, r) in file.at(level).enumerate() {
      if near-frame(r.b) {
        let fill = if i in picked { rgb("#fbd38d") } else {
          let found = in-group.find(a => a.at.index == i)
          if found == none { none } else { tint(found.group) }
        }
        let cut = meridian-sides(r.r)
        for points in r.r { ring(points, fill, 0.4pt + luma(150), b: r.b, cut: cut) }
      }
    }
  }
}

// Zones: tinted, their outline dashed (the borders between their parts left out: one
// area); one spanning cities rounded around them
#let draw-zones(m) = {
  let (zone-sets, zone-areas, zone-towns, drawn-of, ring, shape-page, page, curved, zone-ink, zone-tint, ..) = m
  for (i, (z, (zas, zts))) in zone-sets.zip(zone-areas.zip(zone-towns)).enumerate() {
    let colour = zone-ink(i)
    let line = (paint: colour, thickness: 1.3pt, dash: "dashed", join: "round")
    let rings = z.countries.map(drawn-of).join(default: ()) + zas.map(a => region(a).r).join(default: ())
    for points in rings { ring(points, zone-tint(i), none) }
    // (an edge two of its parts share is inside it)
    let key(a, b) = if (a.at(0), a.at(1)) < (b.at(0), b.at(1)) { repr((a, b)) } else { repr((b, a)) }
    let count = (:)
    for points in rings {
      for (a, b) in (..points, points.first()).windows(2) { let k = key(a, b); count.insert(k, count.at(k, default: 0) + 1) }
    }
    for points in rings {
      let run = ()
      // (the ring on one side of the world: never a stroke across the page)
      let on-page = shape-page(points)
      let on-page = (..on-page, on-page.first())
      for (j, (a, b)) in (..points, points.first()).windows(2).enumerate() {
        if count.at(key(a, b)) == 1 {
          if run.len() == 0 { run.push(on-page.at(j)) }
          run.push(on-page.at(j + 1))
        } else if run.len() > 0 {
          if run.len() >= 2 { place(curve(stroke: line, curve.move(run.first()), ..run.slice(1).map(curve.line))) }
          run = ()
        }
      }
      if run.len() >= 2 { place(curve(stroke: line, curve.move(run.first()), ..run.slice(1).map(curve.line))) }
    }
    if zts.len() > 0 {
      let outline = rounded-hull(zts.map(c => page((c.x, c.y))), 9pt)
      place(polygon(fill: zone-tint(i), stroke: line, ..outline))
    }
    if z.around.len() >= 3 { place(polygon(fill: zone-tint(i), stroke: line, ..shape-page(curved(z.around)))) }
    // (its shape: each polygon with its holes, one path, the holes left out)
    for polygon in z.shape {
      let rings = polygon.map(r => shape-page(curved(r)))
      place(curve(fill: zone-tint(i), fill-rule: "even-odd", stroke: line,
        ..rings.map(r => (curve.move(r.first()), ..r.slice(1).map(curve.line), curve.close())).join()))
    }
  }
}

// Over the areas: the lines by their points, the regions flows leave from or go to, the
// countries shown's outlines, the polar circle
#let draw-outlines(m) = {
  let (traced, traced-at, flow-zones: zones, shown, pole, s, sign, flat, thinned, ring, drawn-of, approximate,
    dashed, ..) = m
  let all = (m.states)()
  // Lines by their points, in their style
  for (l, pts) in traced.zip(traced-at) {
    if pts.len() >= 2 { place(curve(stroke: line-styles.at(l.style), curve.move(pts.first()), ..pts.slice(1).map(curve.line))) }
  }
  // The regions flows leave from or go to, in their flow's colour
  for z in zones {
    for p in z.places.filter(p => "rings" in p) {
      for points in p.rings { ring(points, z.colour.lighten(72%), 0.5pt + z.colour.lighten(20%)) }
    }
  }
  for code in shown {
    let rings = drawn-of(code)
    let cut = meridian-sides(rings)
    for points in rings { ring(points, none, 0.7pt + black, b: all.at(code).b, cut: cut) }
    if approximate(code) { dashed(code, white, 0.7pt, black) }
  }
  // Centred on a pole: its polar circle, dashed
  if pole != none {
    let circle-points = thinned(range(181).map(i => (i * 2 * s - 180 * s, sign * 66.56 * s)).map(flat))
    place(curve(stroke: (paint: rgb("#1f5a8f"), thickness: 0.6pt, dash: "dashed"),
      curve.move(circle-points.first()), ..circle-points.slice(1).map(curve.line)))
  }
}

// The circles around what is too small to see
#let draw-circles(m) = {
  let (circles-at, sets, group-areas, near-frame, k, unit, page, group-colours, groups-n, s, ..) = m
  let all = (m.states)()
  // A region asked too small to see at this scale (Hawaii beside the United States): a
  // circle around it
  for (x, y) in circles-at {
    place(dx: x - circle-size, dy: y - circle-size, circle(radius: circle-size, stroke: 1.2pt + rgb("#d9822b")))
  }
  // A grouped country or region too small to see (Malta, Cyprus among Europe's) and apart
  // from its group's others: a circle around it in its group's colour; one beside them
  // shows by their colour (Luxembourg, Lebanon)
  // (a country's main part and those near it, its frame: not its far islands)
  let grouped-parts = sets.enumerate().map(((i, g)) => g.countries.filter(c => c not in g.ruled).map(code => (all.at(code).f, i))).join(default: ())
  grouped-parts += group-areas.map(a => {
    let largest = region(a).r.first()
    ((calc.min(..largest.map(p => p.at(0))), calc.min(..largest.map(p => p.at(1))),
      calc.max(..largest.map(p => p.at(0))), calc.max(..largest.map(p => p.at(1)))), a.group)
  })
  for (n, (b, i)) in grouped-parts.enumerate() {
    let grown = (b.at(0) - s, b.at(1) - s, b.at(2) + s, b.at(3) + s)  // a degree around
    let apart = grouped-parts.enumerate().all(((m, (c, j))) => m == n or j != i or not touches(grown, c))
    if apart and near-frame(b) and calc.max((b.at(2) - b.at(0)) * k * unit, (b.at(3) - b.at(1)) * unit) < 10pt {
      let (x, y) = page(((b.at(0) + b.at(2)) / 2, (b.at(1) + b.at(3)) / 2))
      place(dx: x - 7pt, dy: y - 7pt, circle(radius: 7pt, stroke: 1.4pt + if i >= groups-n { sets.at(i).shade.darken(20%) } else { palette.at(group-colours.at(i)).darken(20%) }))
    }
  }
}

// The reliefs, the lakes and the rivers
#let draw-waters(m) = {
  let (lands, lines, seas, past, year, tints, water, ring, near-frame, pole, flat, runs, spans, moved, thinned,
    ..) = m
  let atlas = atlas-of()
  for l in lands {
    let cut = meridian-sides(l.item.r)
    for points in l.item.r { ring(points, tints.at(l.item.c), none, cut: cut) }
  }
  // (a lake a river drawn ends at, its course cut there: drawn as that river's water, its
  // outline the river's blue, a reservoir as thin as the river read as its course, not a gap)
  let river-ends = lines.map(l => l.item.l.map(p => (p.first(), p.last())).join()).join(default: ())
  // (a reservoir filled after a past map's year: not there, its river's course drawn instead)
  let filled(lake) = not past or lake.at("y", default: 0) <= year
  for lake in atlas.lakes {
    if near-frame(lake.b) and filled(lake) {
      let (x0, y0, x1, y1) = lake.b
      let fed = river-ends.any(((x, y)) => x >= x0 - 5 and x <= x1 + 5 and y >= y0 - 5 and y <= y1 + 5)
      for points in lake.r.map(unring) {
        if fed { ring(points, rgb("#b5d2ec"), (paint: rgb("#3b7dc4"), thickness: 1.1pt, join: "round")) } else { ring(points, water, 0.3pt + luma(160)) }
      }
    }
  }
  for w in seas.filter(w => w.item.lake) {
    let cut = meridian-sides(w.item.r)
    for points in w.item.r { ring(points, rgb("#b5d2ec"), 0.3pt + luma(160), cut: cut) }
  }
  for l in lines {
    // (a past map: its course through the reservoirs not filled yet too)
    let courses = l.item.l + if past { l.item.at("h", default: ()).filter(under => under.y > year).map(under => under.l).join(default: ()) } else { () }
    let all-runs = if pole != none { courses.map(p => runs(p.map(flat))).join(default: ()) } else {
      spans.map(d => courses.map(p => runs(moved(p, d)))).join().join(default: ())
    }
    for run in all-runs {
      let kept = thinned(run)
      if kept.len() >= 2 {
        // (a river that runs only in the rains, Australia's Cooper Creek: dashed)
        place(curve(stroke: (paint: rgb("#3b7dc4"), thickness: 1.1pt, join: "round", cap: "round",
            dash: if l.item.at("i", default: 0) == 1 { (3pt, 2pt) } else { none }),
          curve.move(kept.first()), ..kept.slice(1).map(curve.line)))
      }
    }
  }
}

// The parallels asked: those the frame crosses, dashed, each named where it hides no name
// nor dot: at the map's right edge, else its left (centred on a pole: circles round it,
// named below the pole, else above, left, right), none where all would
#let draw-parallels(m) = {
  let (placed, marks, bw, bh, s, lang, pole, sign, cy, h, unit, px, py, ..) = m
  let taken = placed.map(((at, _, _, (w, h))) => (at.at(0), at.at(1), at.at(0) + w, at.at(1) + h)) + marks.map(
    ((x, y)) => (x - 3pt, y - 3pt, x + 3pt, y + 3pt))
  let free((x, y), m) = x >= 0pt and y >= 0pt and x + m.width <= bw and y + m.height <= bh and taken.all(b =>
    b.at(2) < x or b.at(0) > x + m.width or b.at(3) < y or b.at(1) > y + m.height)
  for par in PARALLELS {
    let y = par.at * s
    let name = text(6.5pt, style: "italic", fill: luma(60), par.names.at(if lang == none { "en" } else { lang }))
    let m = measure(name)
    let line-style = (paint: luma(80), thickness: if par.at == 0 { 0.8pt } else { 0.6pt }, dash: (3pt, 2pt))
    if pole == none and (y < cy - h / 2 or y > cy + h / 2) { continue }
    if pole != none and sign * par.at <= 0 { continue }
    let (ox, oy) = (px(0), py(0))
    let r = (90 - sign * par.at) * s * unit
    if pole == none {
      place(line(start: (0pt, py(y)), end: (bw, py(y)), stroke: line-style))
    } else {
      place(dx: ox - r, dy: oy - r, circle(radius: r, stroke: line-style))
    }
    let spots = if pole == none {
      ((bw - m.width - 3pt, py(y) - m.height - 2pt), (3pt, py(y) - m.height - 2pt))
    } else {
      ((ox - m.width / 2, oy + r + 1pt), (ox - m.width / 2, oy - r - m.height - 1pt),
        (ox - r - m.width - 2pt, oy - m.height / 2), (ox + r + 2pt, oy - m.height / 2))
    }
    let spot = spots.find(q => free(q, m))
    if spot != none {
      place(dx: spot.at(0), dy: spot.at(1), haloed(name))
      taken.push((spot.at(0), spot.at(1), spot.at(0) + m.width, spot.at(1) + m.height))
    }
  }
}

// Routes: each its way in its colour (a land route dashed), an arrowhead at its end and
// one halfway, seen a turn east or west too
#let draw-routes(m) = {
  let (trips, ink, pole, full, curved, flat, moved, fx0, fy0, fx1, fy1, thinned, px, py, ..) = m
  for (i, t) in trips.enumerate() {
    let colour = ink(i)
    let line = (paint: colour, thickness: 1.5pt, join: "round", cap: "round", dash: if t.by == "land" { "dashed" } else { none })
    for d in if pole != none { (0,) } else { range(-2, 3).map(j => j * full) } {
      // (centred on a pole, the way as drawn: the clip of the page cuts it)
      let way = if pole != none { curved(t.way, closed: false).map(flat) } else { moved(t.way, d) }
      let (xs, ys) = (way.map(p => p.at(0)), way.map(p => p.at(1)))
      if not touches((calc.min(..xs), calc.min(..ys), calc.max(..xs), calc.max(..ys)), (fx0, fy0, fx1, fy1)) { continue }
      let kept = thinned(way)
      let last = (px(way.last().at(0)), py(way.last().at(1)))
      if kept.last() != last { kept.push(last) }
      if kept.len() < 2 { continue }
      // Its end short of the place's dot, the arrowhead there, pointing the way it comes
      // from 8pt back (not the last few steps of a port's mouth)
      let back = range(kept.len() - 1).rev().find(j => unit-of(kept.at(j), kept.last()).at(2) >= 8)
      let (ux, uy, _) = unit-of(kept.at(if back == none { 0 } else { back }), kept.last())
      let tip = (kept.last().at(0) - ux * (dot + 0.8pt), kept.last().at(1) - uy * (dot + 0.8pt))
      kept.last() = (tip.at(0) - ux * 4pt, tip.at(1) - uy * 4pt)
      place(curve(stroke: line, curve.move(kept.first()), ..kept.slice(1).map(curve.line)))
      head(tip, ux, uy, 6pt, colour)
      // Halfway along it, its direction
      let lengths = range(1, kept.len()).map(j => unit-of(kept.at(j - 1), kept.at(j)).at(2))
      let (total, run) = (lengths.sum(), 0)
      for (j, l) in lengths.enumerate() {
        if run + l >= total / 2 and l > 0 {
          let (ux, uy, _) = unit-of(kept.at(j), kept.at(j + 1))
          let f = (total / 2 - run) / l
          let a = kept.at(j)
          head((a.at(0) + (kept.at(j + 1).at(0) - a.at(0)) * f + ux * 2.5pt, a.at(1) + (kept.at(j + 1).at(1) - a.at(1)) * f + uy * 2.5pt), ux, uy, 5pt, colour)
          break
        }
        run += l
      }
    }
  }
}

// Flows: their curved arrows
#let draw-flows(m) = {
  let (curves, ..) = m
  for c in curves {
    let (ux, uy, _) = unit-of(c.c, c.b)
    let (vx, vy, _) = unit-of(c.a, c.c)
    let size = calc.min(calc.max(6pt, c.width * 2.2), c.length / 3)
    let start = (c.a.at(0) + vx * c.gaps.at(0), c.a.at(1) + vy * c.gaps.at(0))
    let tip = (c.b.at(0) - ux * c.gaps.at(1), c.b.at(1) - uy * c.gaps.at(1))
    let end = (tip.at(0) - ux * size * 0.8, tip.at(1) - uy * size * 0.8)
    place(curve(stroke: (paint: c.colour, thickness: c.width, cap: "butt"), curve.move(start), curve.quad(c.c, end)))
    head(tip, ux, uy, size, c.colour)
  }
}

// The proportional circles, the rings, the dots and icons, the capes' dots, the names
#let draw-marks(m) = {
  let (bubbles, rings-at, marks, drawable, glyphs, ticks, placed, ..) = m
  // Proportional circles, the largest under
  for b in bubbles.sorted(key: b => -b.r / 1pt) {
    let (x, y) = b.at
    place(dx: x - b.r, dy: y - b.r, circle(radius: b.r, fill: rgb(214, 47, 47, 70), stroke: 0.8pt + rgb("#b52020")))
  }
  for (x, y) in rings-at {
    place(dx: x - ring-size, dy: y - ring-size, circle(radius: ring-size, fill: rgb("#b5d2ec"), stroke: 1.2pt + rgb("#1f5a8f")))
  }
  for (i, (x, y)) in marks.enumerate() {
    if drawable.at(i) {
      place(dx: x - icon-size / 2, dy: y - icon-size / 2, glyphs.at(i))
    } else {
      // (an icon not found: the app reads its word in it)
      if glyphs.at(i) != none { place(dx: x, dy: y, glyphs.at(i)) }
      place(dx: x - dot, dy: y - dot, circle(radius: dot, fill: rgb("#d62f2f"), stroke: 0.6pt + white))
    }
  }
  for (x, y) in ticks {
    place(dx: x - 1.6pt, dy: y - 1.6pt, circle(radius: 1.6pt, fill: luma(50), stroke: 0.5pt + white))
  }
  // A name placed further: a thin line from its place to it
  for ((ax, ay), _, from, (lw, lh)) in placed.filter(p => p.at(2) != none) {
    let (x, y) = from
    let to = (calc.max(ax, calc.min(x, ax + lw)), calc.max(ay, calc.min(y, ay + lh)))
    place(line(start: from, end: to, stroke: 0.5pt + luma(90)))
  }
  for ((ax, ay), body, ..) in placed {
    place(dx: ax, dy: ay, haloed(body))
  }
}

// The locator in the corner the map needs least: the one covering the fewest names and dots,
// then the least of the regions and groups asked, then the least of the countries shown's
// land (top right, bottom right, top left, bottom left on a tie); none centred on a pole
#let add-locator(drawn, m) = {
  let (frame, bw, bh, px, py, areas, group-areas, sets, shown, year, placed, marks, ..) = m
  let (all, history) = ((m.states)(), (m.borders)())
  let small = locator-map(frame, calc.min(bw, bh) * 0.3)
  let m = measure(small)
  let (lw, lh) = (m.width, m.height)
  let pad = 4pt
  let corners = ((bw - lw - pad, pad), (bw - lw - pad, bh - lh - pad), (pad, pad), (pad, bh - lh - pad))
  let overlap(a, b) = calc.max(0pt, calc.min(a.at(2), b.at(2)) - calc.max(a.at(0), b.at(0))) / 1pt * calc.max(0pt, calc.min(a.at(3), b.at(3)) - calc.max(a.at(1), b.at(1))) / 1pt
  let on-page(b) = {
    let ((ax, ay), (zx, zy)) = ((px(b.at(0)), py(b.at(3))), (px(b.at(2)), py(b.at(1))))
    (calc.min(ax, zx), calc.min(ay, zy), calc.max(ax, zx), calc.max(ay, zy))
  }
  let picked = (areas + group-areas).map(a => on-page(region(a).b)) + sets.map(g => g.countries).join(default: ()).map(code => on-page(all.at(code).f))
  // (the countries shown's land: their coarse outlines on the page, a corner's points in them)
  let lands = shown.map(code => coarse-outlines(year, history).at(code, default: all.at(code).r)).join(default: ())
    .map(ring => ring.map(((x, y)) => (px(x), py(y))))
  let on-land((x, y)) = lands.any(ring => {
    let inside = false
    for (i, (bx, by)) in ring.enumerate() {
      let (ax, ay) = ring.at(i - 1)
      if (ay > y) != (by > y) and x < ax + (bx - ax) * ((y - ay) / (by - ay)) { inside = not inside }
    }
    inside
  })
  let cost((x, y)) = {
    let here = (x - pad, y - pad, x + lw + pad, y + lh + pad)
    let names = placed.filter(((at, _, _, (w, h))) => overlap(here, (at.at(0), at.at(1), at.at(0) + w, at.at(1) + h)) > 0).len()
    let dots = marks.filter(((mx, my)) => mx >= here.at(0) and mx <= here.at(2) and my >= here.at(1) and my <= here.at(3)).len()
    let samples = range(5).map(i => range(4).map(j => (x + lw * (i + 0.5) / 5, y + lh * (j + 0.5) / 4))).join()
    (names + dots, picked.map(c => overlap(here, c)).sum(default: 0), samples.filter(on-land).len())
  }
  let (x, y) = corners.sorted(key: cost).first()
  box(width: bw, height: bh, { place(top, drawn); place(top, dx: x, dy: y, small) })
}

// The scale asked: a bar under the map, a round number of kilometres about a quarter of its
// width, true along the meridians and at the frame's middle latitude (none on a map taller
// than 80° of latitude, the world's: no one scale holds there)
// The north arrow: an arrowhead, its left half black, pointing up, an N above it (the same
// letter in the page's six languages); the map's north is up wherever it is not centred on a pole
#let north-arrow = box(width: 10pt, height: 22pt, {
  place(dx: 5pt - 2.5pt, text(7pt, weight: "bold", "N"))
  place(dy: 9pt, polygon(fill: black, stroke: 0.5pt + black, (5pt, 0pt), (0pt, 12pt), (5pt, 9pt)))
  place(dy: 9pt, polygon(fill: white, stroke: 0.5pt + black, (5pt, 0pt), (10pt, 12pt), (5pt, 9pt)))
})

// Under the map: its scale bar (`scale`, left), its north arrow (`north`, right)
#let add-scale(drawn, m, scale: true, north: false) = {
  let (s, unit, bw, ..) = m
  let bar = if scale {
    let km-per-pt = KM-PER-DEGREE / s / (unit / 1pt)
    let wanted = bw / 1pt / 4 * km-per-pt
    let magnitude = calc.pow(10, calc.floor(calc.log(wanted)))
    let km = (5, 2, 1).map(f => f * magnitude).find(v => v <= wanted)
    let length = km / km-per-pt * 1pt
    let km-text = if km == calc.round(km) { str(int(km)) } else { str(km) }
    let bar = box(height: 14pt, width: length + 30pt, {
      place(dy: 9pt, rect(width: length / 2, height: 3pt, fill: black, stroke: 0.5pt + black))
      place(dx: length / 2, dy: 9pt, rect(width: length / 2, height: 3pt, fill: white, stroke: 0.5pt + black))
      place(dx: -2pt, text(7pt, "0"))
      place(dx: length - 4pt, text(7pt, km-text + " km"))
    })
    bar
  } else { none }
  // (the scale alone as ever, under the map's left edge)
  if not north { return stack(spacing: 3pt, drawn, pad(left: 2pt, bar)) }
  let row = grid(columns: (1fr, auto), align: (left + bottom, right + bottom),
    if bar == none { [] } else { pad(left: 2pt, bar) }, if north { pad(right: 2pt, north-arrow) } else { [] })
  stack(spacing: 3pt, drawn, block(width: bw, row))
}

// The legend under the map, when it has anything to say (add-legend's keys); the map alone else
#let add-legend(drawn, m) = {
  let (kinds, town-icons, drawable, draw-icon, traced, sets, zone-sets, trips, values, value-unit, most-valued,
    bubble-r, ink, tint, zone-ink, zone-tint, hatch, lang, past, others, shown, page, bw, bh, approximate, shades, groups-n, ..) = m
  let all = (m.states)()
  let outlined = others + shown + sets.map(g => g.countries).join(default: ())
  // (the legend's word only when a dashed line is seen: one of them within the frame)
  let seen(q) = { let (x, y) = page(q); x >= 0pt and x <= bw and y >= 0pt and y <= bh }
  let approximate-drawn = past and outlined.filter(approximate).any(code =>
    all.at(code).at("l", default: ()).any(line => line.any(seen)))
  let edge-sample = (paint: luma(110), thickness: 0.7pt, dash: "dashed")
  let named-kinds = kinds.enumerate().filter(((_, k)) => k != none)
  // The icons' legend: each label once, its icon
  let icon-keys = ()
  for (i, spec) in town-icons.enumerate() {
    if spec != none and spec.label != none and drawable.at(i, default: false) and icon-keys.all(k => k.label != spec.label) {
      icon-keys.push((label: spec.label, glyph: draw-icon(spec.word, size: 10pt)))
    }
  }
  let named-lines = traced.filter(l => l.name != none)
  let any-key = sets.len() + zone-sets.len() + trips.len() + named-kinds.len() + values.len() + icon-keys.len()
  if any-key + named-lines.len() == 0 and not approximate-drawn { drawn } else {
    // The legend under the map: each group's colour and its name, each route's line, each
    // kind of flow's arrow, in their order
    let key(sample, name) = box(inset: (right: 5pt), stack(dir: ltr, spacing: 3pt, sample, text(8pt, name)))
    let arrow(colour, thickness, dash) = box(width: 16pt, height: 7pt, {
      place(dy: 3.5pt, line(length: 11pt, stroke: (paint: colour, thickness: thickness, dash: dash)))
      place(dx: 10pt, polygon(fill: colour, (0pt, 0.5pt), (6pt, 3.5pt), (0pt, 6.5pt)))
    })
    // (a pattern's sample larger: two of its lines seen at least)
    let (sw, sh) = if hatch { (14pt, 11pt) } else { (10pt, 7pt) }
    // (the shades first, the map's subject: their unit, then each class, light to dark)
    // (each its own key: a long legend goes on to the next line)
    let keys = if shades == none { () } else {
      (box(text(8pt, shades.unit + ":")),) + range(groups-n, sets.len()).map(i => key(box(width: sw, height: sh, fill: tint(i), stroke: 0.5pt + luma(110)), sets.at(i).name))
    }
    keys += sets.slice(0, groups-n).enumerate().map(((i, g)) => key(box(width: sw, height: sh, fill: tint(i), stroke: 0.5pt + luma(110)), g.name))
    keys += trips.enumerate().map(((i, t)) => key(arrow(ink(i), 1.5pt, if t.by == "land" { "dashed" } else { none }), t.name))
    keys += named-kinds.map(((i, k)) => key(arrow(ink(trips.len() + i), 2pt, none), k))
    keys += zone-sets.enumerate().map(((i, z)) => key(box(width: sw, height: sh, fill: zone-tint(i),
      stroke: (paint: zone-ink(i), thickness: 1pt, dash: "dashed")), z.name))
    keys += named-lines.map(l => key(box(width: 16pt, height: 7pt, place(dy: 3.5pt, line(length: 16pt, stroke: line-styles.at(l.style)))), l.name))
    keys += icon-keys.map(k => key(box(height: 10pt, k.glyph), k.label))
    if approximate-drawn {
      let word = (fr: "frontière approximative", en: "approximate border", de: "ungefähre Grenze",
        es: "frontera aproximada", it: "confine approssimativo", pt: "fronteira aproximada")
      keys.push(key(box(width: 16pt, height: 7pt, place(dy: 3.5pt, line(length: 16pt, stroke: edge-sample))),
        word.at(if lang == none { "en" } else { lang })))
    }
    // The circles: the largest value's and a round one below it, each its number
    if values.len() > 0 {
      let written(v) = {
        let t = if type(v) == float and v == calc.round(v) { str(int(v)) } else { str(v) }
        if text.lang in comma-languages { t.replace(".", ",") } else { t }
      }
      let small = round-below(most-valued / 4)
      // (each number with its unit: "35,7 millions d'habitants")
      let sample(v) = {
        let r = bubble-r(v)
        box(grid(columns: 2, column-gutter: 3pt, align: horizon,
          circle(radius: r, fill: rgb(214, 47, 47, 70), stroke: 0.8pt + rgb("#b52020")), text(8pt, written(v) + " " + value-unit)))
      }
      keys += (box(inset: (right: 5pt), grid(columns: 2, column-gutter: 8pt, align: horizon, sample(most-valued), sample(small))),)
    }
    stack(spacing: 5pt, drawn, block(width: bw, {
      set text(8pt)
      set par(leading: 0.6em)
      keys.join([ ])
    }))
  }
}

// One map (map's, or an inset's): its stages in their order (docs/how-it-works.md), each a
// function above, what they find handed on in one dictionary (`m`)
#let one-map(countries: (), cities: (), regions: (), rivers: (), reliefs: (), waters: (), groups: (),
  routes: (), flows: (), year: none, pole: none, labels: true, values: (:), unit: none, zones: (),
  names: auto, frame: none, points: (), lines: (), icon: auto, width: 8cm, height: 7cm, least: 4, borders: none,
  lang: auto, silent: (:), numbers: (:), locator: false, scale: false, north: false, parallels: false, hatch: false, shades: none) = context {
  if type(north) != bool { panic("north is true (a north arrow under the map) or false, not " + repr(north)) }
  if north and pole != none {
    panic("a map centred on a pole has no one north (it lies toward the pole, or away from it): north: false")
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
  let m = (lang: lang, quiet: quiet, number-of: number-of, numbered: numbered, shades: shades, year: year, pole: pole, past: year != none and year < today-from, s: atlas-scale,
    states: () => all, borders: () => borders, values: values, value-unit: unit, hatch: hatch,
    draw-icon: if icon == auto { atlas-icon } else { icon })
  // Each name found in the atlas, never guessed
  m += read-shown(m, countries, regions, groups)
  m += (zone-sets: read-zones(m, zones))
  m += area-colours(m)
  m += read-towns(m, cities, values, points)
  m += (traced: read-lines(lines))
  m += read-moving(m, routes, flows)
  m += route-colours(m)
  m += find-places(m, rivers, reliefs, waters)
  // The frame, the projection
  m += frame-boxes(m, frame)
  m += frame-extent(m, least)
  if m.moving and pole == none and not m.framed { m += names-room(m, width, height) }
  m += map-projection(m, width, height)
  m += map-clip(m)
  m += map-page(m)
  m += map-outlines(m)
  // The names wanted, then placed
  m += town-labels(m)
  m += area-labels(m)
  m += (curves: flow-curves(m))
  m += flow-labels(m)
  m += passed-labels(m, cities, waters, reliefs)
  m += (wanted: country-labels(m, countries-to-name(m, countries, names)))
  m += place-names(m, labels)
  // The shapes, from the back to the front
  m += map-styles(m, hatch)
  let drawn = box(width: m.bw, height: m.bh, clip: true, fill: m.water, {
    draw-land(m)
    draw-regions(m)
    draw-zones(m)
    draw-outlines(m)
    draw-circles(m)
    draw-waters(m)
    if parallels { draw-parallels(m) }
    draw-routes(m)
    draw-flows(m)
    draw-marks(m)
  })
  // Around the map: the locator, the scale, the legend
  let drawn = if not locator or pole != none { drawn } else { add-locator(drawn, m) }
  // (a scale on a map of less than 80° of latitude, or centred on a pole; a north arrow asked)
  let scaled = scale and not (pole == none and m.h > 80 * m.s)
  let drawn = if not scaled and not north { drawn } else { add-scale(drawn, m, scale: scaled, north: north) }
  add-legend(drawn, m)
}

// The kinds of places asked by their names, each name written on the map unless `labels` says
// otherwise: `labels` auto (the map's choice: every name, the countries' when two or more are
// shown), true (every name, the grouped countries' too), false (none), or each kind's, auto,
// true or false, (countries: true, reliefs: false); a place asked as (name: "…", label: false)
// drawn, its name not written (a map to fill in: the place asked unnamed, the others named).
// Each kind's names as the map finds them, those not written ("silent", by kind), those marked
// by a number or a letter instead of their name (`numbers`, by kind: an exercise's map, "what
// is river 2?"), whether any is written (`on`) and the countries' names' choice (`countries`:
// auto, true, false). "numbers": a kind's places (or every kind's) each the next number, in
// the kinds' order then the places', after those asked theirs (label: 2)
#let label-kinds = ("countries", "cities", "regions", "rivers", "reliefs", "waters")
#let read-labels(labels, places) = {
  let form = "labels is auto, true, false, \"numbers\", or each kind's, (countries: true, rivers: \"numbers\"): a kind is " + label-kinds.join(", ") + ", each auto, true, false or \"numbers\""
  let choice(v) = v == auto or type(v) == bool or v == "numbers"
  if type(labels) == dictionary {
    for (kind, v) in labels {
      if kind not in label-kinds or not choice(v) { panic(form + ", not " + repr(kind) + ": " + repr(v)) }
    }
  } else if not choice(labels) {
    panic(form + ", not " + repr(labels))
  }
  let of(kind) = if type(labels) == dictionary { labels.at(kind, default: auto) } else { labels }
  let names = (:)
  let silent = (:)
  let numbers = (:)
  let mark(v) = (type(v) == int and v > 0) or (type(v) == str and v.len() > 0 and v.clusters().len() <= 3)
  for (kind, items) in places {
    let written = of(kind) != false
    let all = ()
    let quiet = ()
    let marked = (:)
    for item in items {
      if type(item) == dictionary {
        let keys = item.keys().filter(k => k not in ("name", "label"))
        let label = item.at("label", default: true)
        if type(item.at("name", default: none)) != str or keys.len() > 0 or not (type(label) == bool or mark(label)) {
          panic("a place of " + kind + " is its name, or (name: \"…\", label: false): drawn, its name not written, or (name: \"…\", label: 2): a number or a letter in its place; not " + repr(item))
        }
        all.push(item.name)
        if label == false { quiet.push(item.name) } else if label != true { marked.insert(item.name, label) }
      } else {
        all.push(item)  // (its name, checked as ever further on)
      }
    }
    names.insert(kind, all)
    silent.insert(kind, if written { quiet } else { all })
    numbers.insert(kind, marked)
  }
  // (the kinds numbered: each place not asked its own mark nor silent the next number left)
  let used = numbers.values().map(m => m.values()).join(default: ()).filter(v => type(v) == int)
  let next = 1
  for kind in label-kinds.filter(k => of(k) == "numbers" and k in names) {
    for name in names.at(kind).filter(n => n not in silent.at(kind) and n not in numbers.at(kind)) {
      while next in used { next += 1 }
      numbers.at(kind).insert(name, next)
      used.push(next)
    }
  }
  // (numbered countries: those asked, each its mark; a grouped one's or a frame's never named)
  (names: names, silent: silent, numbers: numbers, on: labels != false,
    countries: if of("countries") == "numbers" { auto } else { of("countries") })
}

// A country with its far parts or lands (its overseas departments, its archipelagos across
// the sea, Greenland beside Denmark): the country's map, each far one in an inset under it,
// named, at its own scale (an island seen, half a degree around it at least), its cities in it;
// a far part like its main land (Alaska, Hawaii: "w") whenever the country is shown. `insets:
// false` draws them where they are (the world). Else, and with routes, flows, groups, zones, values, a frame, a year or a pole, one map.
// `borders`: the past's, given by notosaurus-atlas-history's map (a past year drawn only with them)
// The largest cities of the map's countries, asked among its cities ((largest: 5), or
// (largest: 3, each: true) each country's): the atlas's most populated (Natural Earth's
// POP_MAX), by their names with their country ("Lyon, FR": never a homonym), in their order
#let largest-cities(asked, codes) = {
  let form = "the largest cities are (largest: 5), or (largest: 3, each: true) each country's: how many of the map's countries'"
  for key in asked.keys() {
    if key not in ("largest", "each") { panic(form + ", not " + repr(key)) }
  }
  let n = asked.largest
  let each = asked.at("each", default: false)
  if type(n) != int or n < 1 or type(each) != bool { panic(form + ", not " + repr(asked)) }
  if codes.len() == 0 {
    panic("the largest cities are the map's countries': name them (countries, groups or zones), or name the cities")
  }
  let theirs = atlas.cities.filter(c => c.c in codes).sorted(key: c => -c.p)
  let first(cs) = cs.slice(0, calc.min(n, cs.len()))
  let picked = if each { codes.map(code => first(theirs.filter(c => c.c == code))).join(default: ()) } else { first(theirs) }
  // (its English name, one of its six the map writes in the document's language; else its first)
  picked.map(c => {
    let en = c.ln.at(languages.position(l => l == "en"), default: -1)
    c.n.at(if en >= 0 { en } else { 0 }) + ", " + short-code(c.c)
  })
}

#let map(countries: (), cities: (), regions: (), rivers: (), reliefs: (), waters: (), groups: (),
  zones: (), routes: (), flows: (), circles: none, points: (), lines: (), frame: none, pole: none, year: none,
  labels: auto, insets: true, locator: false, scale: false, north: false, parallels: false, print: "colour", icon-set: auto,
  width: 8cm, height: 7cm, lang: auto, borders: none, shades: none) = {
  if print not in ("colour", "bw") {
    panic("print is \"colour\" or \"bw\" (a page printed in black and white: each group and zone a black pattern), not " + repr(print))
  }
  if type(insets) != bool { panic("insets is true (far lands each in an inset under the map) or false (where they lie), not " + repr(insets)) }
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
  // default) of about as many places each, their bounds rounded to two figures
  let shade-form = "shades is (values: (\"France\": 120, \"Spain\": 94), unit: \"inhabitants per km²\"): each country's or region's value, and their unit as the legend writes it; classes: 2 to 6 (4 by default), or breaks: (50, 100, 200), the classes' bounds"
  let shades = if shades == none { none } else {
    if type(shades) != dictionary or "values" not in shades or "unit" not in shades { panic(shade-form) }
    for key in shades.keys() {
      if key not in ("values", "unit", "classes", "breaks") { panic("shades holds values, a unit, classes or breaks, not \"" + key + "\"") }
    }
    let vals = shades.values
    if type(vals) != dictionary or vals.len() == 0 or vals.values().any(v => type(v) not in (int, float)) {
      panic(shade-form + "; values not " + repr(vals))
    }
    if type(shades.unit) not in (str, content) { panic(shade-form + "; unit not " + repr(shades.unit)) }
    let breaks = shades.at("breaks", default: none)
    if breaks == none {
      let k = shades.at("classes", default: 4)
      if type(k) != int or k < 2 or k > 6 { panic(shade-form + "; classes not " + repr(k)) }
      // (a bound rounded to two figures: 1234 → 1200, 0.0456 → 0.046)
      let nice(x) = if x == 0 { 0 } else {
        let d = calc.floor(calc.log(calc.abs(x)))
        calc.round(x / calc.pow(10.0, d - 1)) * calc.pow(10.0, d - 1)
      }
      let sorted = vals.values().sorted()
      let n = sorted.len()
      // (the lowest class never empty, a bound never twice)
      breaks = range(1, k).map(j => nice(sorted.at(calc.min(n - 1, calc.floor(j * n / k))))).dedup().filter(x => x > sorted.first())
    } else {
      if "classes" in shades { panic("shades takes classes or breaks, not both") }
      if (type(breaks) != array or breaks.len() < 1 or breaks.len() > 5 or breaks.any(x => type(x) not in (int, float))
        or range(1, breaks.len()).any(j => breaks.at(j) <= breaks.at(j - 1))) {
        panic(shade-form + "; breaks (one to five numbers, rising) not " + repr(breaks))
      }
    }
    (values: vals, unit: shades.unit, breaks: breaks)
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
    lang: lang, silent: read.silent, numbers: read.numbers, parallels: parallels, hatch: print == "bw", shades: shades)
  let whole() = one(countries: countries, cities: cities, regions: regions, values: values, zones: zones, frame: frame,
    points: points, lines: lines, width: width, height: height, locator: locator, scale: scale, north: north)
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
      let b = find-in(all, name, what, near).b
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
  let main = one(countries: countries.filter(n => n not in far), regions: regions.filter(n => n not in far),
    cities: cities.zip(homes).filter(((_, h)) => h == none).map(((c, _)) => c), width: width, height: height,
    locator: locator, scale: scale, north: north, rivers: in-place(rivers, river-homes, none),
    reliefs: in-place(reliefs, relief-homes, none), waters: in-place(waters, water-homes, none))
  let columns = calc.min(far.len(), 3)
  let gutter = 4pt
  // (each inset half the map's width at most, and half its main map's height: one alone, Hawaii
  // under the United States, was as large as the map, taller than it)
  let iw = (width - gutter * (columns - 1)) / calc.max(columns, 2)
  context {
    let ih = calc.min((iw - 4pt) * 0.75, measure(main).height / 2)
    let insets = far.map(n => block(stroke: 0.5pt + luma(110), inset: 2pt, breakable: false, stack(spacing: 2pt,
      context {
        let lang = if lang == auto { text.lang } else { lang }
        text(7.5pt, weight: "bold", label-of(n, atlas.countries.at(country-code(n)), if lang in languages { lang }))
      },
      one(countries: (n,), cities: cities.zip(homes).filter(((_, h)) => h == n).map(((c, _)) => c),
        rivers: in-place(rivers, river-homes, n), reliefs: in-place(reliefs, relief-homes, n),
        waters: in-place(waters, water-homes, n), width: iw - 4pt, height: ih, least: 0.5),
    )))
    stack(spacing: 6pt, main, grid(columns: columns, gutter: gutter, ..insets))
  }
}
