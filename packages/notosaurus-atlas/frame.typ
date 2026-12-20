// The map's frame: the box it shows (asked, or around what it shows), the room its names
// take, its projection, its clip, its page, the outlines it draws, its grid.

#import "data.typ": *
#import "geometry.typ": *
#import "names.typ": *
#import "find.typ": *

// The geometry plugin (plugin/: Rust, built to WebAssembly): map-clip's rings, a layer at once
#let geometry = plugin("geometry.wasm")
// (a length as Typst keeps it, its raw value: a point is 127 of them; the plugin's lengths in it,
// the page's points the same to the last digit)
#let RAW = 1pt / 127

// A frame asked (a continent, a part of the world, a country, a region, a sea): its boxes, it
// alone, whatever else is drawn (an empire's lands in Africa framed on Africa, the rest cut); a
// name the atlas lacks refused: each box or its refusal
#let asked-frame-lookup(m, frame) = {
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
      return refusal("no place called \"" + name + "\" to frame the map on (a continent or a part of one, a country, a region of a country shown, a sea): another, or leave the frame out")
    }
    found.sorted(key: x => -size(x.b)).first().b
  })
}

// The frame's boxes: the countries, regions, groups and cities asked; else the rivers, reliefs
// and waters (an ocean only when nothing smaller is); a frame asked alone: (boxes, framed)
#let frame-boxes(m, frame) = {
  let (lenient, shown, areas, towns, sets, grouped, group-areas, zone-sets, zone-areas, zone-towns, traced, trips, arrows,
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
  // The shades' shapes of one's own framed whole
  boxes += sets.map(g => g.at("shapes", default: ()).map(polygon => bounds(polygon))).join(default: ())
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
  let left = ()
  if framed {
    let asked = if type(frame) == str { (frame,) } else { frame }
    let found = asked-frame-lookup(m, frame)
    for (name, b) in asked.zip(found) { left += left-if-refused(b, "frame", name, lenient) }
    // (lenient: a frame the atlas lacks left out, the map framed as without it)
    let found = found.filter(b => not refused(b))
    if left.len() > 0 and found.len() == 0 { framed = false } else { boxes = found }
  }
  if boxes.len() == 0 { panic("a map shows at least one country, city, region, group, zone, route, flow, river, relief, water, point or line") }
  (boxes: boxes, framed: framed, left-out: m.left-out + left)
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
  // Room around (a tenth, a few degrees at least: a city alone shows its region, points and
  // lines alone their names around them); a map of areas (a small country, a region's areas)
  // grown the less the more they span, their own extent once its longer side reaches `least`:
  // never a band 2° high in a frame of 4
  let least = least * s
  let (cx, cy) = ((x0 + x1) / 2, (y0 + y1) / 2)
  let areas = boxes.any(b => b.at(0) != b.at(2) or b.at(1) != b.at(3))
  let grown = if areas { calc.max(0, least - calc.max(x1 - x0, y1 - y0)) } else { least }
  let (w, h) = (calc.max(x1 - x0, grown) * 1.2, calc.max(y1 - y0, grown) * 1.2)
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
// (left, right, `frame`), whether a point is in it (`inside`). Its name (`projection`) and
// whether it puts the atlas's points on a plane of its own (`plane`: each point through `flat`,
// a long side cut every degree first, `densified`; the outlines cut to the frame there, never
// copied a turn east or west), or draws them as they are, a longitude shortened by `k`.
// Centred on a pole (the Arctic, Antarctica): azimuthal equidistant, a point as far from
// the middle as from the pole, in the direction of its longitude (Greenwich down for the
// north, up for the south); framed on what is shown, down to 50° of latitude at most.
// A large frame of the middle latitudes (ALBERS: so many degrees of latitude and of longitude
// at least, its middle so far from the equator and the poles, north or south: Russia, Canada,
// the United States, Europe, Asia): an Albers equal-area conic, as a school atlas draws them,
// each area as large as it is (a country of the north never swollen beside one of the south,
// shades and circles compared true), its parallels arcs, its meridians converging: its standard
// parallels a sixth of its latitudes in from its edges, its middle meridian the frame's; one
// reaching nearer the equator than ALBERS.off (Asia down to Indonesia: its cone opened wide, half
// the page empty) as ever. Asked (`projection: "albers"`) on another frame too, never across the
// equator's middle; refused with a pole. Not with a zoom inset's own frame
#let ALBERS = (lat: 20, lon: 30, from: 20, to: 75, off: 10)

// (a latitude what is shown reaches a pole from: Antarctica's -90°, not Greenland's 83.6°)
#let POLAR = 85

// (degrees under which what a plane asked for shows (a city, a small country) is given the
// equirectangular frame's room)
#let SMALL-PLANE = 10

// A large continent the conic leaves (LAMBERT: what is shown so many degrees of latitude and
// of longitude at least, less than the world's: Africa, South America, Asia whole, Oceania):
// Lambert's azimuthal equal-area, centred on the frame's middle, as the atlases draw a continent
// (the one statistics draw Europe on, EPSG:3035), each area as large as it is, every direction
// from its middle true; equatorial on the equator, oblique off it. Asked (`projection:
// "lambert"`) on another frame too; refused with a pole. Not with a zoom inset's own frame
#let LAMBERT = (lat: 30, lon: 30, most: 180)

// The world, or nearly (EARTH: what is shown so many degrees of longitude wide at least, its
// middle so near Greenwich at most): Equal Earth (Šavrič, Patterson and Jenny, 2018), as the
// atlases of today draw it, each area as large as it is, its parallels straight, its meridians
// curving to the poles, the world an oval; centred on Greenwich, the 180th meridian its edge,
// the whole world's longitudes (routes or flows framed across the Pacific: equirectangular as
// ever). Asked (`projection: "equal-earth"`) on another frame too, centred on Greenwich all the
// same
#let EARTH = (lon: 200, off: 30)

// Equal Earth's constants (its polynomial's, A1 to A4), on a sphere a radian long
#let EQUAL-EARTH = (a1: 1.340264, a2: -0.081106, a3: 0.000893, a4: 0.003796, m: calc.sqrt(3) / 2)

// (the frame around points on the plane, `grow` times as large: cx, cy, w, h)
#let fitted(points, grow) = {
  let (xs, ys) = (points.map(q => q.at(0)), points.map(q => q.at(1)))
  ((calc.min(..xs) + calc.max(..xs)) / 2, (calc.min(..ys) + calc.max(..ys)) / 2,
    (calc.max(..xs) - calc.min(..xs)) * grow, (calc.max(..ys) - calc.min(..ys)) * grow)
}

// Which projection a map is on, from what is shown (`boxes`), the frame frame-extent found
// (cx, cy, w, h, k) and what was asked (`asked`, `pole`): (projection, family: "equirectangular",
// "polar" or "curved" (a plane of its own, its parallels or meridians curved), pole, lat0, lat1,
// middle: the frame's latitudes, along, up: what is shown's spans in degrees). Pure: no data read
#let pick-projection(boxes, pole, asked, moving, zoomed, s, k, cx, cy, w, h) = {
  let (lat0, lat1) = (calc.max((cy - h / 2) / s, -LAT-MOST), calc.min((cy + h / 2) / s, LAT-MOST))
  let middle = (lat0 + lat1) / 2
  // (its spans those of what is asked, not of its frame grown around them: Chile's 10° of
  // longitude, framed 30° wide, no conic)
  // (across the 180th meridian the short way round, `spread`'s: Australia, New Zealand and Samoa
  // 60° wide, not 340°, as with Fiji)
  let (sa, sb) = spread(boxes)
  let (along, up) = (calc.min(calc.max(..boxes.map(b => b.at(2))) - calc.min(..boxes.map(b => b.at(0))), sb - sa) / s,
    (calc.max(..boxes.map(b => b.at(3))) - calc.min(..boxes.map(b => b.at(1)))) / s)
  // (what is shown reaching a pole, Antarctica, on no plane by itself: the conic draws a pole as
  // an arc, Antarctica's ring along it a hole the sea's colour in it, Equal Earth a strip under
  // an empty page; equirectangular as ever, or centred on its pole, `pole:`)
  let polar = boxes.any(b => b.at(1) <= -POLAR * s or b.at(3) >= POLAR * s)
  // (so on `projection: auto`, without routes or flows, centred on that pole, azimuthal, as
  // `pole:` draws it: Antarctica whole, round its pole, never a strip 360° wide)
  if pole == none and asked == auto and polar and not moving and zoomed == none {
    pole = if boxes.any(b => b.at(1) <= -POLAR * s) { "south" } else { "north" }
  }
  let albers = pole == none and zoomed == none and calc.abs(lat0 + lat1) > 4 and (asked == "albers"
    or asked == auto and not polar and up >= ALBERS.lat and along >= ALBERS.lon and calc.abs(middle) >= ALBERS.from
      and calc.abs(middle) <= ALBERS.to and (lat0 >= ALBERS.off or lat1 <= -ALBERS.off))
  // (the world's countries framed across the Pacific, the narrower way round: Equal Earth,
  // the whole world from Greenwich; routes or flows across the Pacific, as they were framed;
  // points on either side of the 180th meridian, framed the short way round, never)
  let earth = pole == none and not albers and zoomed == none and (asked == "equal-earth"
    or asked == auto and not polar and calc.min(along, w / k / s) >= EARTH.lon and (not moving or calc.abs(cx / k / s) <= EARTH.off))
  // (a continent neither takes: Lambert's azimuthal equal-area, centred on its frame)
  let lambert = pole == none and not albers and not earth and zoomed == none and (asked == "lambert"
    or asked == auto and not polar and up >= LAMBERT.lat and along >= LAMBERT.lon and along < LAMBERT.most)
  let (projection, family) = if pole != none { ("azimuthal", "polar") } else if albers { ("albers", "curved") } else if earth {
    ("equal-earth", "curved")
  } else if lambert { ("lambert", "curved") } else { ("equirectangular", "equirectangular") }
  (projection: projection, family: family, pole: pole, lat0: lat0, lat1: lat1, middle: middle, along: along, up: up)
}

// A projection's plane: its points through it, many at once (`flats`), and back (`unflat`: a
// curved plane's only); `sign` the pole's on a polar one, the frame's latitudes (lat0, lat1,
// middle) and middle meridian (lon0, degrees) the curved ones'
#let plane-of(projection, sign, s, lat0, lat1, middle, lon0) = {
  let (albers, lambert, earth) = (projection == "albers", projection == "lambert", projection == "equal-earth")
  // (the conic's constants, its points in atlas units: a radian `big` long, its middle parallel
  // at the frame's middle latitude; a longitude taken the short way round from the middle
  // meridian: Chukotka's beside Alaska's)
  let rad = calc.pi / 180
  let (p1, p2) = (lat0 + (lat1 - lat0) / 6, lat1 - (lat1 - lat0) / 6)
  let n = (calc.sin(p1 * rad) + calc.sin(p2 * rad)) / 2
  let c = calc.pow(calc.cos(p1 * rad), 2) + 2 * n * calc.sin(p1 * rad)
  let big = s / rad
  let r-of(lat) = calc.sqrt(calc.max(0, c - 2 * n * calc.sin(lat * rad))) / n
  let r0 = if albers { r-of(middle) } else { 0 }
  // (Lambert's: its middle's latitude's sine and cosine, a point's distance from the middle
  // through `kk`; a longitude taken the short way round, as the conic's)
  let (sin1, cos1) = (calc.sin(middle * rad), calc.cos(middle * rad))
  // (Equal Earth's: a parallel's latitude through its parametric one, θ, and the polynomial; a
  // longitude as the atlas keeps it, Chukotka's beyond 180° cut at the edge by the ring that
  // draws it, the geometry plugin's `wrapped`)
  let (a1, a2, a3, a4, mm) = (EQUAL-EARTH.a1, EQUAL-EARTH.a2, EQUAL-EARTH.a3, EQUAL-EARTH.a4, EQUAL-EARTH.m)
  // (points on the projection's plane, written in one loop: a call a point, Typst keeping
  // some 300 bytes for each, put a world map's tens of thousands of points over its memory)
  let flats(points) = {
    let out = ()
    if earth {
      for (x, y) in points {
        let t = calc.asin(mm * calc.sin(y / s * rad)).rad()
        let (t2, t6) = (t * t, calc.pow(t, 6))
        out.push((big * x / s * rad * calc.cos(t) / (mm * (a1 + 3 * a2 * t2 + t6 * (7 * a3 + 9 * a4 * t2))),
          big * t * (a1 + a2 * t2 + t6 * (a3 + a4 * t2))))
      }
    } else if albers {
      for (x, y) in points {
        let d = x / s - lon0
        let t = n * (d - 360 * calc.round(d / 360)) * rad
        let r = calc.sqrt(calc.max(0, c - 2 * n * calc.sin(y / s * rad))) / n
        out.push((big * r * calc.sin(t), middle * s + big * (r0 - r * calc.cos(t))))
      }
    } else if lambert {
      for (x, y) in points {
        let d = x / s - lon0
        let l = (d - 360 * calc.round(d / 360)) * rad
        let (sp, cp, cl) = (calc.sin(y / s * rad), calc.cos(y / s * rad), calc.cos(l))
        let kk = calc.sqrt(2 / calc.max(1e-9, 1 + sin1 * sp + cos1 * cp * cl))
        out.push((big * kk * cp * calc.sin(l), middle * s + big * kk * (cos1 * sp - sin1 * cp * cl)))
      }
    } else {
      for (x, y) in points {
        let (r, a) = (90 * s - sign * y, x / s * 1deg)
        out.push((r * calc.sin(a), -sign * r * calc.cos(a)))
      }
    }
    out
  }
  // (a point of the conic's plane back to the atlas's: a name's place on a land, the frame's
  // latitudes and longitudes for the locator)
  let unflat = if earth {
    // (its parametric latitude found again by Newton's method, a few steps)
    ((u, v)) => {
      let target = v / big
      let t = target
      for _ in range(8) {
        let (t2, t6) = (t * t, calc.pow(t, 6))
        t -= (t * (a1 + a2 * t2 + t6 * (a3 + a4 * t2)) - target) / (a1 + 3 * a2 * t2 + t6 * (7 * a3 + 9 * a4 * t2))
      }
      let (t2, t6) = (t * t, calc.pow(t, 6))
      let lon = mm * u / big * (a1 + 3 * a2 * t2 + t6 * (7 * a3 + 9 * a4 * t2)) / calc.cos(t)
      (lon / rad * s, calc.asin(calc.max(-1, calc.min(1, calc.sin(t) / mm))).rad() / rad * s)
    }
  } else if albers {
    ((u, v)) => {
      let (a, b) = (u / big, r0 - (v - middle * s) / big)
      let r = calc.sqrt(a * a + b * b) * (if n < 0 { -1 } else { 1 })
      let t = if n < 0 { calc.atan2(-b, -a) } else { calc.atan2(b, a) }
      let q = (c - calc.pow(r * n, 2)) / (2 * n)
      ((lon0 + t.rad() / n / rad) * s, calc.asin(calc.max(-1, calc.min(1, q))).rad() / rad * s)
    }
  } else if lambert {
    ((u, v)) => {
      let (a, b) = (u / big, (v - middle * s) / big)
      let rho = calc.sqrt(a * a + b * b)
      if rho < 1e-9 { return (lon0 * s, middle * s) }
      let cc = 2 * calc.asin(calc.min(1, rho / 2)).rad()
      let (sc, ccos) = (calc.sin(cc), calc.cos(cc))
      let lat = calc.asin(calc.max(-1, calc.min(1, ccos * sin1 + b * sc * cos1 / rho))).rad()
      let lon = calc.atan2(rho * cos1 * ccos - b * sin1 * sc, a * sc).rad()
      ((lon0 + lon / rad) * s, lat / rad * s)
    }
  }
  // (its constants, for the geometry plugin: the same numbers through the same formulas)
  let consts = (rad: rad, deg: 1deg / 1rad, big: big, n: n, c: c, r0: r0, middle: middle, lon0: lon0, sin1: sin1, cos1: cos1,
    a1: a1, a2: a2, a3: a3, a4: a4, mm: mm)
  (flats: flats, unflat: unflat, consts: consts)
}

// A polar map's frame: each box's edges along its parallels, cut to the reach (50° from the pole
// at most), as drawn: (cx, cy, w, h)
#let fit-polar(boxes, sign, s, flats) = {
  let reach = calc.min(calc.max(..boxes.map(b => 90 * s - sign * (if sign > 0 { b.at(1) } else { b.at(3) }))), 40 * s)
  let points = boxes.map(b => range(13).map(i => b.at(0) + (b.at(2) - b.at(0)) * i / 12).map(x => (b.at(1), b.at(3))
    .map(y => (x, if sign > 0 { calc.max(y, 90 * s - reach) } else { calc.min(y, reach - 90 * s) })))).flatten().chunks(2)
  let (cx, cy, w, h) = fitted(flats(points), 1.1)
  (cx, cy, calc.max(w, h * 0.75, 8 * s), calc.max(h, w * 0.55, 8 * s))
}

// A conic's or Lambert's frame: what is asked, each box's middle parallel and middle meridian as
// drawn, and `lands` (the countries' coarse outlines' points within it), a tenth around each
// way, as the equirectangular frame's: its corners as the cone draws them (a box's southern edge
// longer than its northern) would make the map a third smaller, its names no longer fitting their
// lands; with routes or flows (`moving`), the frame found for them, room for their places'
// names, its edges whole as drawn: Lisbon in its corner. What is small (`small`: a city alone,
// Luxembourg) the room frame-extent gave it at least (w0, h0): a city's region, a small
// country's neighbours; a point alone divided by zero. (cx, cy, w, h, geo-frame: its latitudes
// and longitudes, its edges' points back on the atlas)
#let fit-conic(boxes, moving, geo-frame, lands, small, w0, h0, flats, unflat) = {
  let cross(b) = range(13).map(i => i / 12).map(f => ((b.at(0) + (b.at(2) - b.at(0)) * f, (b.at(1) + b.at(3)) / 2),
    ((b.at(0) + b.at(2)) / 2, b.at(1) + (b.at(3) - b.at(1)) * f))).join()
  let points = flats((if moving { edge-points(geo-frame, 12) } else { boxes.map(cross).join() }) + lands)
  let (cx, cy, w, h) = fitted(points, if moving { 1 } else if lands.len() > 0 { 1.1 } else { 1.2 })
  if small { (w, h) = (calc.max(w, w0), calc.max(h, h0)) }
  (w, h) = (calc.max(w, h * 0.75), calc.max(h, w * 0.55))
  let back = edge-points((cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), 12).map(unflat)
  let (xs, ys) = (back.map(q => q.at(0)), back.map(q => q.at(1)))
  (cx, cy, w, h, (calc.min(..xs), calc.min(..ys), calc.max(..xs), calc.max(..ys)))
}

// Equal Earth's frame: the frame's latitudes, the world's longitudes it reaches (`world`: what is
// shown wide as the world), as drawn; then its latitudes and longitudes again, its edges' points
// back on the atlas, the world's at most: the page grown taller than what was asked shows more,
// Australia and the southern Atlantic under Russia and the United States, drawn and gridded
// there too. (cx, cy, w, h, geo-frame)
#let fit-earth(geo-frame, world, s, flats, unflat) = {
  let (x0, y0, x1, y1) = geo-frame
  let clamped = (if world { -180 * s } else { calc.max(x0, -180 * s) }, calc.max(y0, -90 * s),
    if world { 180 * s } else { calc.min(x1, 180 * s) }, calc.min(y1, 90 * s))
  let (cx, cy, w, h) = fitted(flats(edge-points(clamped, 36)), 1.02)
  (w, h) = (calc.max(w, h * 0.75), calc.max(h, w * 0.45))
  let back = edge-points((cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), 24).map(unflat)
  let (xs, ys) = (back.map(q => q.at(0)), back.map(q => q.at(1)))
  (cx, cy, w, h, (calc.max(calc.min(..xs), clamped.at(0)), calc.max(calc.min(..ys), -90 * s),
    calc.min(calc.max(..xs), clamped.at(2)), calc.min(calc.max(..ys), 90 * s)))
}

#let map-projection(m, width, height) = {
  let (boxes, pole, s, k, cx, cy, w, h, moving, ..) = m
  let (w0, h0) = (w, h)
  let picked = pick-projection(boxes, pole, m.projection-asked, moving, m.zoomed, s, k, cx, cy, w, h)
  let (projection, family, lat0, lat1, middle, along, up) = picked
  let pole = picked.pole
  let plane = family != "equirectangular"
  let sign = if pole == "south" { -1 } else { 1 }
  let lon0 = cx / k / s
  let (flats, unflat, consts) = plane-of(projection, sign, s, lat0, lat1, middle, lon0)
  // (one point: a list of one through `flats`, its formulas written once)
  let flat(q) = flats((q,)).first()
  // (a long side cut every degree first: a parallel, the 49th between the United States and
  // Canada, drawn as the arc it is)
  let densified(points, closed: true) = {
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
  if pole != none {
    (cx, cy, w, h) = fit-polar(boxes, sign, s, flats)
    k = 1
  }
  let geo-frame = (cx / k - w / 2 / k, cy - h / 2, cx / k + w / 2 / k, cy + h / 2)
  if projection in ("albers", "lambert") {
    // (the countries shown or grouped whole, their coarse outlines' points within what is
    // framed: Russia's islands and Chukotka in its map, never cut off; Russia beside Europe's
    // groups its part near them only, as framed)
    let all = (m.states)()
    let lands = if moving { () } else {
      let outlines = coarse-outlines(m.year, (m.borders)())
      // (and the regions asked or grouped: Maine in the United States' Northeast)
      let rings = (m.shown + m.grouped).dedup().map(code => if code in outlines { outlines.at(code) } else { country-rings(all.at(code)) }).join(default: ())
      rings += (m.areas + m.group-areas).map(a => region(a).r).join(default: ())
      rings.join(default: ()).filter(((x, y)) => boxes.any(b => x >= b.at(0) and x <= b.at(2) and y >= b.at(1) and y <= b.at(3)))
    }
    // (a frame asked, on either plane, whatever else is shown (Europe, France in it), or an
    // azimuthal continent's, its countries none shown: the countries whose middle it holds, their
    // coarse outlines' points within it, and the cities asked within it: its middle parallel and
    // meridian alone left out what the cone or the azimuth draws beyond them, Siberia's north
    // coast, Portugal on Europe's conic (its western edge's meridian further west the further
    // south), Lisbon asked dropped)
    let lands = if moving or not (m.framed or (projection == "lambert" and lands.len() == 0)) { lands } else {
      let outlines = coarse-outlines(m.year, (m.borders)())
      let within((x, y)) = boxes.any(b => x >= b.at(0) and x <= b.at(2) and y >= b.at(1) and y <= b.at(3))
      let held = all.pairs().filter(((_, c)) => "t" not in c and within(((c.f.at(0) + c.f.at(2)) / 2, (c.f.at(1) + c.f.at(3)) / 2)))
      let held = held.map(((code, _)) => if code in outlines { outlines.at(code) } else { country-rings(all.at(code)) }).join(default: ()).join(default: ()).filter(within)
      lands + held + (if m.framed { m.towns.map(t => (t.city.x, t.city.y)).filter(within) } else { () })
    }
    (cx, cy, w, h, geo-frame) = fit-conic(boxes, moving, geo-frame, lands, calc.max(along, up) < SMALL-PLANE, w0, h0, flats, unflat)
    k = 1
  }
  if projection == "equal-earth" {
    (cx, cy, w, h, geo-frame) = fit-earth(geo-frame, along >= EARTH.lon, s, flats, unflat)
    k = 1
  }
  let unit = calc.min(width / w, height / h)  // a length per atlas unit
  let (bw, bh) = (w * unit, h * unit)
  let px(x) = (x * k - (cx - w / 2)) * unit
  let py(y) = ((cy + h / 2) - y) * unit
  let left = (cx - w / 2) / k
  let right = (cx + w / 2) / k
  let frame = if family == "curved" { geo-frame } else { (left, cy - h / 2, right, cy + h / 2) }
  // (a point of the atlas within the frame: as drawn, when centred on a pole)
  let inside(q) = {
    let (x, y) = if plane { flat(q) } else { q }
    x >= left and x <= right and y >= cy - h / 2 and y <= cy + h / 2
  }
  // (the meridian a plane's middle lies on, in atlas units: the one opposite it its seam, a way
  // across it cut there; Equal Earth's Greenwich)
  let middle-x = if projection == "equal-earth" { 0 } else { lon0 * s }
  // (what one projection asks of the rest, named: Equal Earth's world edged at the 180th meridian
  // (`world-edge`: its rings cut there, what lies beyond masked), its scale's bar stretched along
  // the middle parallel (`stretched`); Lambert's plane leaving out what is round the point
  // opposite its middle (`antipode`))
  let world-edge = projection == "equal-earth"
  let stretched = projection == "equal-earth"
  let antipode = if projection == "lambert" { let (u, v) = unflat((cx, cy)); (u + 180 * s, -v) }
  (projection: projection, family: family, world-edge: world-edge, stretched: stretched, antipode: antipode, plane: plane, pole: pole, sign: sign, flat: flat, flats: flats, unflat: unflat,
    densified: densified, plane-consts: consts, k: k, cx: cx, cy: cy, w: w, h: h, unit: unit, bw: bw, bh: bh, px: px, py: py, left: left,
    right: right, frame: frame, inside: inside, middle-x: middle-x)
}

// What outlines are drawn with: cut to the frame, a little beyond (fx0, fx1, fy0, fy1; clipped,
// runs), thinned, seen a turn east or west too (spans, moved), drawn (ring)
#let map-clip(m) = {
  let (pole, plane, s, sign, flats, densified, cx, cy, w, h, k, unit, left, right, moving, ..) = m
  // A ring cut to the frame, a little beyond (Sutherland-Hodgman): what isn't seen isn't
  // drawn, the figure stays light
  let (fx0, fx1) = (left - (right - left) * 0.05, right + (right - left) * 0.05)
  let (fy0, fy1) = (cy - h * 0.55, cy + h * 0.55)
  let at-x(a, b, x) = (x, a.at(1) + (b.at(1) - a.at(1)) * (x - a.at(0)) / (b.at(0) - a.at(0)))
  let at-y(a, b, y) = (a.at(0) + (b.at(0) - a.at(0)) * (y - a.at(1)) / (b.at(1) - a.at(1)), y)
  // (a side of the frame: its axis, 0 x or 1 y, its bound, the side kept, low or high; the test
  // written in the loop, never a function called a point: Typst keeps some 300 bytes for each
  // call, a map's tens of thousands of points hundreds of megabytes)
  let cut(points, axis, bound, low) = {
    let out = ()
    for (i, b) in points.enumerate() {
      let a = points.at(i - 1)
      let (va, vb) = (a.at(axis), b.at(axis))
      let (in-a, in-b) = if low { (va >= bound, vb >= bound) } else { (va <= bound, vb <= bound) }
      if in-b {
        if not in-a { out.push(if axis == 0 { at-x(a, b, bound) } else { at-y(a, b, bound) }) }
        out.push(b)
      } else if in-a { out.push(if axis == 0 { at-x(a, b, bound) } else { at-y(a, b, bound) }) }
    }
    out
  }
  let clipped(points) = {
    let p = cut(points, 0, fx0, true)
    if p.len() > 0 { p = cut(p, 0, fx1, false) }
    if p.len() > 0 { p = cut(p, 1, fy0, true) }
    if p.len() > 0 { p = cut(p, 1, fy1, false) }
    p
  }
  // Points as drawn (thin), a square of the page `detail` wide its cell (a point by default)
  // (centred on a pole, every coast of the Arctic in the frame: a point and a half)
  let step = (if pole != none { 1.6 } else { 1 }) * m.at("detail", default: 1pt).abs / 1pt
  // (the world's width, a turn east or west)
  let full = 360 * s
  // (a conic's or Equal Earth's ring thinned first on the atlas's grid, by half a cell of the
  // page: a point the page's thinning would take for its neighbour never put through the
  // projection's trigonometry, Europe's coasts a third as many; the page's thinning after, as ever)
  let before-cell = step * 1pt / unit / 2
  // (on Lambert's azimuthal plane, a ring round the point opposite its middle, Antarctica on a
  // map of Asia, left out: drawn round the whole plane, it covered the map)
  let antipode = m.antipode
  let before(points) = if m.family != "curved" { points } else {
    if antipode != none and points.len() > 2 {
      let (ax, ay) = antipode
      let (xs, ys) = (points.map(q => q.at(0)), points.map(q => q.at(1)))
      let (x0, x1, y0, y1) = (calc.min(..xs), calc.max(..xs), calc.min(..ys), calc.max(..ys))
      if ay >= y0 and ay <= y1 and range(-1, 2).any(t => ax + t * full >= x0 and ax + t * full <= x1) { return () }
    }
    let kept = ()
    let cell = none
    for (x, y) in points {
      let here = (calc.floor(x / before-cell), calc.floor(y / before-cell))
      if here != cell { kept.push((x, y)); cell = here }
    }
    kept
  }
  // (px and py written in the loop, as the projection writes them: no call a point)
  let (x0, y0) = (cx - w / 2, cy + h / 2)
  let thinned(points) = {
    let on-page = ()
    for q in points { on-page.push(((q.at(0) * k - x0) * unit, (y0 - q.at(1)) * unit)) }
    thin(on-page, step)
  }
  // (runs on the page drawn thinned, each in `stroke`)
  let stroked(runs, stroke) = for run in runs {
    let line = thinned(run)
    if line.len() >= 2 { polyline(line, stroke) }
  }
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
  // (and on a frame across the 180th meridian: what lies beyond it drawn there, Fiji's east)
  let spans = if not plane and (moving or left < -180 * s or right > 180 * s) { (0, full, -full) } else { (0,) }
  let moved(points, d) = if d == 0 { points } else {
    let out = ()
    for (x, y) in points { out.push((x + d, y)) }
    out
  }
  // (lines on the page as their runs within the frame: through the plane, each side cut every
  // degree first when `densify`; else each seen a turn east or west too, `spans`)
  let line-runs(lines, densify: false) = if plane {
    lines.map(p => runs(flats(if densify { densified(p, closed: false) } else { p }))).join(default: ())
  } else { spans.map(d => lines.map(p => runs(moved(p, d)))).join().join(default: ()) }
  // (its sides but the seams, as lines: each run from one seam to the next; `seam-at`, each
  // seam's index, the side from that point to the next)
  let unseamed(points, seam-at) = {
    let pieces = ((points.first(),),)
    for (i, (a, b)) in (..points, points.first()).windows(2).enumerate() {
      if i in seam-at { pieces.push((b,)) } else { pieces.last().push(b) }
    }
    // (the last run on into the first when the ring's start is no seam: one line, no break)
    if pieces.len() > 1 and pieces.last().len() >= 2 {
      pieces = (pieces.last() + pieces.first().slice(1), ..pieces.slice(1, -1))
    }
    pieces.filter(p => p.len() >= 2)
  }
  // A ring drawn: `sides` its shape's sides along the 180th meridian (meridian-sides of all its
  // rings; its own alone by default); `least`, the size on the page it is drawn from (a lake, a
  // land around: one too small to see left out, the figure light; a place asked always drawn)
  // (on Equal Earth, a ring beyond the 180th meridian, as the atlas keeps a land across it on
  // one side, Chukotka's east of 180°: cut there, its part beyond drawn at the world's other
  // edge, where it is)
  let edge = 180 * s
  // (its points worked out by the geometry plugin (plugin/src/lib.rs), a layer's rings in one
  // call: each through the projection, a long side cut every degree first, cut to the frame,
  // put on the page and thinned, a copy a turn east or west where it meets the frame, its seams
  // found, the same numbers as Typst's to the last digit. `items`, each ring as (p: its points,
  // b: its box or none, g: its group, the rings whose sides along the meridian are its sides, or
  // sd: those sides, l: the least it is drawn from, raw): for each its parts, each
  // (drawn: ((d, its points on the page), ...), seams: each seam's index, its own points or none))
  let config = cbor.encode((plane: plane, curved: m.family == "curved", projection: m.projection, pole: pole != none,
    sign: sign, s: s, k: k, x0: cx - w / 2, y0: cy + h / 2, unit: unit / RAW, step: step, fx0: fx0, fx1: fx1, fy0: fy0,
    fy1: fy1, spans: spans, full: full, edge: edge, world-edge: m.world-edge, before-cell: before-cell, antipode: antipode,
    consts: m.plane-consts))
  let prepared(items) = if items.len() == 0 { () } else { eval(str(geometry.rings(config, cbor.encode(items))), scope: (r: RAW)) }
  // (`later`, a fill or none: its fill now, its outline later, over what is drawn between (the
  // elevation's tints), in that fill: (now, later), from one pass through the projection)
  let one-ring(points, part, fill, stroke, later: auto) = {
    let (drawn, seam-at, own) = part
    let points = if own == none { points } else { own }
    let n = points.len()
    let seams = seam-at.map(i => (points.at(i), points.at(calc.rem(i + 1, n))))
    let seamed = stroke != none and seams.len() > 0
    // (its seams covered in its own colour: two parts of a land side by side, the page showed
    // through between them, a pale line down Chukotka; an opaque colour only, a tint left alone)
    let cover = if seams.len() > 0 and type(fill) == color and fill.components().last() == 100% {
      (paint: fill, thickness: 0.8pt)
    }
    // (its points on the page's plane, a copy moved by `d`: its sides cut to the frame)
    let on-plane(points, d) = if plane { line-runs((points,), densify: true) } else { runs(moved(points, d)) }
    if later == auto {
      for (d, kept) in drawn {
        place(polygon(fill: fill, stroke: if seamed { none } else { stroke }, ..kept))
        if cover != none { for side in seams { stroked(on-plane(side, d), cover) } }
        if seamed { for piece in unseamed(points, seam-at) { stroked(on-plane(piece, d), stroke) } }
      }
    } else {
      let now = for (d, kept) in drawn {
        place(polygon(fill: fill, stroke: none, ..kept))
        if cover != none { for side in seams { stroked(on-plane(side, d), cover) } }
      }
      let after = for (d, kept) in drawn {
        place(polygon(fill: later, stroke: if seamed { none } else { stroke }, ..kept))
        if seamed { for piece in unseamed(points, seam-at) { stroked(on-plane(piece, d), stroke) } }
      }
      (now, after)
    }
  }
  // (`pre`, its parts as `prepare` found them with the rest of its layer: none, found alone)
  let parts-of(points, b, sides, least, pre) = if pre != none { pre } else {
    prepared(((p: points, b: b, sd: sides, l: least / RAW),)).first()
  }
  let ring(points, fill, stroke, b: none, sides: none, least: 0pt, pre: none) = for part in parts-of(points, b, sides, least, pre) {
    one-ring(points, part, fill, stroke)
  }
  // (a ring's fill now, its outline later: one-ring's `later`)
  let ring-parts(points, fill, stroke, later: none, b: none, sides: none, least: 0pt, pre: none) = {
    let parts = parts-of(points, b, sides, least, pre).map(part => one-ring(points, part, fill, stroke, later: later))
    (parts.map(p => p.at(0)).join(default: none), parts.map(p => p.at(1)).join(default: none))
  }
  // A layer's rings at once, for `ring`'s `pre`: each (p: its points, b: its box or none, g: its
  // group or none, l: the least it is drawn from, a length); each ring's parts, in their order
  let prepare(items) = prepared(items.map(i => (p: i.p, b: i.at("b", default: none), g: i.at("g", default: none),
    l: i.at("l", default: 0pt) / RAW)))
  // A polygon with its holes (its rings, the outer one first: an elevation class's, a veil with
  // an enclave left out) as a path's pieces on the page, each ring as `ring` draws it (cut to
  // the frame, thinned, a turn east or west, Equal Earth's edge), for one curve filled
  // even-odd: each copy of it seen its own pieces, none when nothing of it is. Its points first
  // thinned on the atlas's grid by a cell of the page (as `before`, on any projection: a fill's
  // edge needs no finer, a continent's tints a fraction of their points put through the rest),
  // then cut to the frame only when it crosses it
  let fill-cell = 2 * before-cell
  let gridded(points) = {
    let kept = ()
    let cell = none
    for (x, y) in points {
      let here = (calc.floor(x / fill-cell), calc.floor(y / fill-cell))
      if here != cell { kept.push((x, y)); cell = here }
    }
    kept
  }
  // (a ring stored by delta, `packed`: read back and thinned in one pass, unring's and gridded's)
  let unpacked(flat) = {
    let kept = ()
    let cell = none
    let (x, y) = (0, 0)
    for p in flat.chunks(2) {
      x += p.at(0)
      y += p.at(1)
      let here = (calc.floor(x / fill-cell), calc.floor(y / fill-cell))
      if here != cell { kept.push((x, y)); cell = here }
    }
    kept
  }
  let shape-paths(rings, b: none, packed: false) = {
    let rings = rings.map(if packed { unpacked } else { gridded })
    let (x0, x1) = if b != none { (b.at(0), b.at(2)) } else { let xs = rings.first().map(q => q.at(0)); (calc.min(..xs), calc.max(..xs)) }
    // (on Equal Earth, a polygon beyond the 180th meridian cut there, its part beyond moved round)
    let sides = if not m.world-edge or (x0 >= -edge and x1 <= edge) { (none,) } else { ("in", "west", "east") }
    let side(points, which) = if which == none { points } else if which == "in" {
      let inner = cut(points, 0, -edge, true)
      if inner.len() > 0 { cut(inner, 0, edge, false) } else { inner }
    } else if which == "west" { moved(cut(points, 0, edge, true), -2 * edge) } else { moved(cut(points, 0, -edge, false), 2 * edge) }
    let out = ()
    for which in sides {
      for d in if plane { (0,) } else { copies(b, spans, (fx0, fy0, fx1, fy1)) } {
        let pieces = ()
        for (i, points) in rings.enumerate() {
          let points = side(points, which)
          let kept = if points.len() < 3 { () } else if plane {
            thinned(clipped(flats(densified(if antipode != none { before(points) } else { points }))))
          } else {
            let inside = b != none and which == none and b.at(0) + d >= fx0 and b.at(2) + d <= fx1 and b.at(1) >= fy0 and b.at(3) <= fy1
            thinned(if inside { moved(points, d) } else { clipped(moved(points, d)) })
          }
          if kept.len() >= 3 { pieces += (curve.move(kept.first()), ..kept.slice(1).map(curve.line), curve.close()) } else if i == 0 { break }
        }
        if pieces.len() > 0 { out.push(pieces) }
      }
    }
    out
  }
  (fx0: fx0, fx1: fx1, fy0: fy0, fy1: fy1, thinned: thinned, stroked: stroked, runs: runs, line-runs: line-runs, full: full,
    spans: spans, moved: moved, ring: ring, ring-parts: ring-parts, prepare: prepare, shape-paths: shape-paths)
}

// The atlas's points on the page: (near-frame, seen-x, page, shape-page, place-of, river-place)
#let map-page(m) = {
  let (pole, plane, s, sign, cx, cy, w, h, k, spans, full, fx0, fx1, fy0, fy1, flat, px, py, left, right, inside, moved,
    runs, frame, ..) = m
  let near-frame(b) = if pole != none {
    // (centred on a pole: what comes within the frame's corners of it)
    90 * s - sign * (if sign > 0 { b.at(3) } else { b.at(1) }) <= calc.sqrt(calc.pow(calc.abs(cx) + w / 2, 2) + calc.pow(calc.abs(cy) + h / 2, 2))
  } else if plane {
    // (on a conic: what meets the frame's latitudes and longitudes, a turn east or west too)
    (0, full, -full).any(d => touches((b.at(0) + d, b.at(1), b.at(2) + d, b.at(3)), frame))
  } else { spans.any(d => touches((b.at(0) + d, b.at(1), b.at(2) + d, b.at(3)), (fx0, fy0, fx1, fy1))) }
  // A point where it is seen (a turn east or west, with routes or flows)
  let seen-x(x) = if plane { x } else {
    let found = spans.map(d => x + d).find(x => x >= fx0 and x <= fx1)
    if found == none { x } else { found }
  }
  // A point of the atlas on the page
  let page((x, y)) = if plane { let (u, v) = flat((x, y)); (px(u), py(v)) } else { (px(seen-x(x)), py(y)) }
  // A shape's points on the page, all on one side of the world (the turn putting its middle
  // nearest the frame's): a line or an outline across the 180th meridian never split in two
  let shape-page(points) = if plane or points.len() == 0 { points.map(page) } else {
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
      let (x, y) = if plane { flat(q) } else { (q.at(0) * k, q.at(1)) }
      calc.abs(x - cx) / w + calc.abs(y - cy) / h
    }
    if found.len() == 0 { none } else { found.sorted(key: off).first() }
  }
  let river-place(item) = {
    let pts = if plane { item.l.join().filter(inside) } else {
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
  let (pole, plane, fx0, fx1, s, past, year, areas, group-areas, about, near-frame, runs, spans, moved, thinned,
    unit, ..) = m
  let (all, history) = ((m.states)(), (m.borders)())
  // A country's outline at the frame's scale: on a wide frame (a continent or more), its
  // coarse one ("q": simplified for a world map, its specks left out), the same borders as
  // its neighbours'; its full one else (a country, a region, an inset). A conic's or Equal
  // Earth's frame wide by the longitudes its middle parallel spans, as the equirectangular's:
  // its plane's width, a third narrower, drew Russia on its full outline, twice the points,
  // twice as long; its corners' longitudes, a cone's spread far apart in the north, Europe coarse
  let wide = if m.family == "curved" {
    let (cx, cy, w, unflat, ..) = m
    unflat((cx + w / 2, cy)).at(0) - unflat((cx - w / 2, cy)).at(0)
  } else { fx1 - fx0 }
  let coarse = pole != none or wide >= COARSE * s
  let coarse-of = if coarse { coarse-outlines(year, history) } else { (:) }
  // (a country whose regions are drawn: the outline they make, their edges' own points; its
  // own, another source's coarser line, ran beside them, the regions over it here and there)
  let regioned = if past or coarse { () } else { (areas + group-areas).map(a => a.at.code).dedup() }
  // (a regional map: each country's fine outline and regions, those it has; FINE-FROM)
  let fine = (not past and not coarse and not plane and TOLERANCE-UNITS * unit >= FINE-FROM
    and calc.max(m.w, m.h) <= FINE-SPAN * s)
  let fine-codes = if fine { atlas-of().at("fine", default: ()) } else { () }
  let regions-of = if fine { code => fine-regions(code, near: (m.fx0, m.fy0, m.fx1, m.fy1)) } else { regions-file }
  // (a country's fine outline only where the frame meets it, its file's other rings left packed:
  // Canada, the United States, Russia and China shown on a map of Nova Scotia read Canada's alone)
  let fine-of(code) = if code in fine-codes and near-frame(all.at(code).b) { fine-outline(code) } else { () }
  let outline(code) = {
    let own = if code in regioned { regions-of(code).outline } else { () }
    if own.len() > 0 { own } else {
      let found = fine-of(code)
      if found.len() > 0 { found } else if code in coarse-of { coarse-of.at(code) } else { country-rings(all.at(code)) }
    }
  }
  // (a regioned country's waters its regions surround, fine: drawn as water over its outline)
  let holes(code) = if fine and code in regioned { regions-of(code).at("holes", default: ()) } else { () }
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
    let all-runs = (m.line-runs)(lines)
    for run in all-runs {
      let kept = thinned(run)
      if kept.len() >= 2 {
        let path = (curve.move(kept.first()), ..kept.slice(1).map(curve.line))
        if fill != none { place(curve(stroke: (paint: fill, thickness: thickness * 3, cap: "round"), ..path)) }
        place(curve(stroke: (paint: paint, thickness: thickness, dash: "dashed"), ..path))
      }
    }
  }
  (coarse: coarse, fine: fine, regions-of: regions-of, outline: outline, holes: holes, drawn-of: drawn-of, others: others,
    approximate: approximate, dashed: dashed)
}

// A regional map's rivers, reliefs and waters (m.fine: map-outlines'): each found one's lines
// and rings fine/<kind>.cbor's, those it has (a sea joined of parts, each part's), its names,
// box and places as ever; none on another map
#let fine-places(m) = {
  if not m.fine { return (:) }
  let swapped(found, file, key) = if found.len() == 0 { found } else {
    let (fine, all) = (fine-places-file(file), places-file(file))
    found.map(f => {
      let index = f.item.at("index", default: none)
      if index == none { return f }
      let own(i) = unpack(fine.at(i)).at(key, default: all.at(i).at(key, default: ()))
      let item = f.item
      item.insert(key, if type(index) == array { index.map(own).join(default: ()) } else { own(index) })
      f + (item: item)
    })
  }
  let (lines, lands, seas, ..) = m
  (lines: swapped(lines, "rivers.cbor", "l"), lands: swapped(lands, "reliefs.cbor", "r"), seas: swapped(seas, "waters.cbor", "r"))
}

// The room a grid's labels take around the map (grid: true or a step), the map drawn within the
// rest of width × height: as wide on each side as its widest label (a latitude's, a polar map's
// longitude's), as high above and below as a label; none without a grid
#let grid-room(grid, lang, pole) = {
  if grid == false { return (left: 0pt, right: 0pt, top: 0pt, bottom: 0pt) }
  // (the widest a label can be: two figures, three for a polar map's longitudes, and the
  // step's decimals)
  let tail = if grid == true or grid == calc.round(grid) { 0 } else { grid - calc.floor(grid) }
  let samples = (88 + tail, -88 - tail).map(v => degrees(v, "lat", lang))
  if pole != none { samples += (178 + tail, -178 - tail).map(v => degrees(v, "lon", lang)) }
  let side = calc.max(..samples.map(t => measure(grid-label(t)).width)) + GRID-TICK + GRID-GAP
  let high = measure(grid-label("0°")).height + GRID-TICK + GRID-GAP
  (left: side, right: side, top: high, bottom: high)
}

// The grid asked: its steps in degrees, its parallels (`lats`: each latitude and its place on
// the page, y; centred on a pole, its circle's radius) and meridians (`lons`: each longitude and
// its x; centred on a pole, its ray from the pole, `from` and `to` the pole's page point and its
// far end, `start` how far from the pole it begins); none when not asked. `true`: the first
// of GRID-STEPS drawing 10 lines or fewer across the frame's longer way (France's every 2°, the
// world's every 30°), centred on a pole 5 circles or fewer from the pole to its farthest corner
// (each crosses the map twice), its meridians every 30°; a step given, every line at it;
// one drawing more than 100 lines across the map refused
#let GRID-STEPS = (1, 2, 5, 10, 15, 20, 30)

// (the multiples of a step from a to b, rounded: 47.5, never 47.49999)
#let grid-multiples(a, b, step) = range(calc.ceil(a / step - 1e-9), calc.floor(b / step + 1e-9) + 1).map(i => calc.round(i * step, digits: 4))

// (the grid's steps, latitude's and longitude's, for spans `across` and `up` in degrees; centred
// on a pole (`polar`), 5 circles at most, its meridians every 30°; over 100 lines refused)
#let grid-steps(grid, across, up, polar: false) = {
  let chosen(span, most) = { let found = GRID-STEPS.find(step => span / step <= most); if found == none { 30 } else { found } }
  let (lat-step, lon-step) = if grid != true { (grid, grid) } else if not polar {
    let step = chosen(calc.max(across, up), 10)
    (step, step)
  } else { (chosen(up, 5), 30) }
  if across / lon-step > 100 or up / lat-step > 100 {
    panic("grid: " + repr(grid) + " draws " + str(calc.floor(calc.max(across / lon-step, up / lat-step))) + " lines across this map: a step of "
      + str(calc.ceil(calc.max(across, up) / 100)) + "° or more, or grid: true (a step chosen for the map)")
  }
  (lat-step, lon-step)
}

// A grid on a conic or Equal Earth (map-grid's, its steps chosen as ever on the frame's latitudes and
// longitudes): each parallel an arc, each meridian a line to its apex, as drawn (`line`, their
// points on the page); a parallel's labels where it crosses the left and right edges (y, y2),
// a meridian's where it crosses the bottom and the top (x, x2), none where it doesn't
#let plane-grid(m, grid) = {
  let (s, frame, flat, px, py, bw, bh, ..) = m
  let (x0, y0, x1, y1) = frame
  let (across, up) = ((x1 - x0) / s, (y1 - y0) / s)
  let (lat-step, lon-step) = grid-steps(grid, across, up)
  let on-page(q) = { let (u, v) = flat(q); (px(u), py(v)) }
  // (each degree along it, a little beyond the frame)
  let lats = grid-multiples(y0 / s, y1 / s, lat-step).filter(v => calc.abs(v) < 90).map(v => {
    let line = range(calc.floor(x0 / s) - 1, calc.ceil(x1 / s) + 2).map(x => on-page((x * s, v * s)))
    // (one that never meets the side edges, on Equal Earth's oval: straight, its labels at its height)
    let flat-line = calc.abs((line.first().at(1) - line.last().at(1)) / 1pt) < 0.5
    let (y, y2) = (crossing(line, 0, 0pt), crossing(line, 0, bw))
    (at: v, line: line, y: if y == none and flat-line { line.first().at(1) } else { y },
      y2: if y2 == none and flat-line { line.last().at(1) } else { y2 })
  })
  // (beyond 80°, toward a pole, only every 30° or so of them, as atlases draw them: five degrees
  // apart, the meridians met there in a knot of ink)
  let through = lon-step * calc.ceil(30 / lon-step - 1e-9)
  let lons = grid-multiples(x0 / s, x1 / s, lon-step).map(v => {
    let most = if calc.abs(calc.rem(v, through)) < 1e-6 { 89 } else { 80 }
    let line = range(calc.max(-most, calc.floor(y0 / s) - 1), calc.min(most, calc.ceil(y1 / s) + 1) + 1).map(y => on-page((v * s, y * s)))
    // (one ending at the frame's bottom or top, on Equal Earth's world, labelled there)
    let (x, x2) = (crossing(line, 1, bh), crossing(line, 1, 0pt))
    let near = 0.03 * bh
    (at: if v > 180 { v - 360 } else if v < -180 { v + 360 } else { v }, line: line,
      x: if x == none and line.first().at(1) >= bh - near { line.first().at(0) } else { x },
      x2: if x2 == none and line.last().at(1) <= near { line.last().at(0) } else { x2 })
  })
  // (a meridian labelled on an edge only a label's room from the one before there: where they
  // converge to a pole near an edge, Asia's top, one label, not a dozen ticks on one another)
  let room = 30pt
  let spaced(lons, key) = {
    let last = none
    let out = ()
    for l in lons.sorted(key: l => if l.at(key) == none { 0pt } else { l.at(key) }) {
      let at = l.at(key)
      if at != none and last != none and at - last < room { l.insert(key, none) } else if at != none { last = at }
      out.push(l)
    }
    out.sorted(key: l => l.at)
  }
  let lons = spaced(spaced(lons, "x"), "x2")
  // (and none on the edge a pole lies on or near, a quarter of the map at most beyond it: the
  // meridians all meet there, a label naming one of them where all of them are)
  // (the pole on the map's middle meridian, the nearest it lies to the page: on Greenwich's, a
  // conic of the United States swung the south pole's point within the page, its bottom unlabelled)
  let near-pole(y) = { let (_, v) = flat((m.middle-x, y)); let at = py(v); at > -bh / 4 and at < bh + bh / 4 }
  let lons = lons.map(l => {
    if near-pole(90 * s) { l.insert("x2", none) }
    if near-pole(-90 * s) { l.insert("x", none) }
    l
  })
  (grid: (lat-step: lat-step, lon-step: lon-step, lats: lats, lons: lons, arcs: true))
}
#let map-grid(m, grid) = {
  if grid == false { return (grid: none) }
  let (pole, sign, s, k, cx, cy, w, h, unit, px, py, ..) = m
  if m.family == "curved" { return plane-grid(m, grid) }
  let (x0, y0) = (cx - w / 2, cy - h / 2)
  // (the frame's spans in degrees, across and up; centred on a pole, round it and from the pole
  // to its farthest corner)
  let far = calc.sqrt(calc.pow(calc.max(calc.abs(x0), calc.abs(x0 + w)), 2) + calc.pow(calc.max(calc.abs(y0), calc.abs(y0 + h)), 2))
  let (across, up) = if pole == none { (w / k / s, h / s) } else { (360, calc.min(far / s, 180)) }
  let (lat-step, lon-step) = grid-steps(grid, across, up, polar: pole != none)
  if pole == none {
    let lats = grid-multiples(y0 / s, (y0 + h) / s, lat-step).filter(v => calc.abs(v) < 90).map(v => (at: v, y: py(v * s)))
    let lons = grid-multiples(x0 / k / s, (x0 + w) / k / s, lon-step).map(v => (at: v, x: px(v * s)))
    return (grid: (lat-step: lat-step, lon-step: lon-step, lats: lats, lons: lons))
  }
  let from = (px(0), py(0))
  let reach = far * unit + 1pt
  let lats = grid-multiples(0, 180, lat-step).filter(d => d > 0 and d * s * unit <= reach).map(d => (at: sign * (90 - d), r: d * s * unit))
  let lons = range(calc.ceil(360 / lon-step - 1e-9)).map(i => calc.round(i * lon-step, digits: 4))
    .map(v => if v > 180 { v - 360 } else { v }).map(v => {
    let (dx, dy) = (calc.sin(v * 1deg), sign * calc.cos(v * 1deg))
    (at: v, from: from, to: (from.at(0) + dx * reach, from.at(1) + dy * reach),
      start: if calc.rem(v, 90) == 0 { 0pt } else { calc.min(lat-step * s * unit, reach) })
  })
  (grid: (lat-step: lat-step, lon-step: lon-step, lats: lats, lons: lons))
}
