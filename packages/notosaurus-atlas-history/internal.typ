// The atlas's past: the borders of a past year, 1815 to 1991 (tools/atlas.py: OpenHistoricalMap's
// states, the land it leaves to none historical-basemaps' before 1900, Natural Earth's from it,
// their names Wikidata's), and a map
// that draws them: notosaurus-atlas's own, given them (its `borders`), so that `year` draws the
// states of then; everything else as notosaurus-atlas draws it. A package reads only its own
// files: the borders read here, by the functions given.

// The present's functions a document uses, from here too (lib.typ: a document importing this
// package alone); the present package itself as `present`
#import "@preview/notosaurus-atlas:0.23.0": population, atlas-icon, map-icons
#import "@preview/notosaurus-atlas:0.23.0" as present

// Its layers (year, from, to: the years each stands for) and the past states' names (their
// keys, the years that have them: a refusal says so)
#let history = json("history.json")
#let past-borders = (
  years: history.years,
  states: history.states,
  layer: year => json("borders/" + str(year) + ".json"),
  coarse: year => json("borders/" + str(year) + "-coarse.json"),
)

// notosaurus-atlas's map, `year` drawing the states of then (from 1815 to 1991)
#let map = present.map.with(borders: past-borders)
