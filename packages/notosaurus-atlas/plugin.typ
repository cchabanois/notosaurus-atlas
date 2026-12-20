// The geometry plugin's settings (plugin/src/map.rs), each level built here alone, its keys
// those its reader reads and nothing else (a key missing or unknown refused there, named): the
// projection (`project`'s), the page (`paged`'s and `inside`'s: the projection too), the clip
// (the other calls': the projection and the page too). An argument left out is sent as none:
// refused by its reader, named. Read by frame.typ (map-projection, map-clip).

// The projection (map-projection's): its name (pick-projection's: "equirectangular",
// "equal-earth", "albers", "lambert", "azimuthal"), the pole's sign on a polar plane (1 north, -1
// south), the atlas's units a degree, its plane's constants (plane-of's `consts`)
#let projection-config(name, sign, s, consts) = (projection: (name: name, sign: sign, s: s, rad: consts.rad,
  deg: consts.deg, big: consts.big, n: consts.n, c: consts.c, r0: consts.r0, middle: consts.middle, lon0: consts.lon0,
  sin1: consts.sin1, cos1: consts.cos1, a1: consts.a1, a2: consts.a2, a3: consts.a3, a4: consts.a4, mm: consts.mm))

// The page (map-projection's), on a projection's config: a point's place on it (its px and py:
// `x-scale` the longitudes' on an equirectangular page, 1 on a plane; `x0`, `y0` the frame's top
// left; `unit` a length per atlas unit, raw), the frame's box (left, right, bottom, top), its
// middle and size (cx, cy, w, h), the moves a shape is seen at (`spans`: 0, a turn east and west
// on an equirectangular page across the 180th meridian or with routes; else 0 alone)
#let page-config(projection, x-scale: none, x0: none, y0: none, unit: none, left: none, right: none, bottom: none,
  top: none, cx: none, cy: none, w: none, h: none, spans: none) = projection + (page: (x-scale: x-scale, x0: x0, y0: y0,
  unit: unit, left: left, right: right, bottom: bottom, top: top, cx: cx, cy: cy, w: w, h: h, spans: spans))

// The clip (map-clip's), on a page's config: the page's cell (`step`, in points), the frame a
// little beyond (fx0, fx1, fy0, fy1), the world's width and its edge (`full`, `edge`: on Equal
// Earth, `world-edge`, its rings cut there), the atlas's grid a curved plane's rings are thinned on
// first (`before-cell`), the point opposite Lambert's middle (`antipode`: none on another plane),
// the plane curved (Equal Earth, Albers, Lambert: a point back through its inverse), centred on
// a pole
#let clip-config(page, step: none, fx0: none, fx1: none, fy0: none, fy1: none, full: none, edge: none,
  world-edge: none, before-cell: none, antipode: none, curved: none, pole: none) = page + (clip: (step: step, fx0: fx0,
  fx1: fx1, fy0: fy0, fy1: fy1, full: full, edge: edge, world-edge: world-edge, before-cell: before-cell,
  antipode: antipode, curved: curved, pole: pole))
