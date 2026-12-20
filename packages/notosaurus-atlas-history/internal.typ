// The atlas's past: the borders of a past year, 1815 to 1991 (tools/atlas.py: OpenHistoricalMap's
// states, the states it lacks made of Natural Earth's countries and divisions, their names
// Wikidata's), and a map
// that draws them: notosaurus-atlas's own, given them (its `borders`), so that `year` draws the
// states of then; everything else as notosaurus-atlas draws it. A package reads only its own
// files: the borders read here, by the functions given.

// The present's functions a document uses, from here too (lib.typ: a document importing this
// package alone); the present package itself as `present`
#import "@preview/notosaurus-atlas:0.30.0": population, atlas-icon, map-icons, atlas-unpack
#import "@preview/notosaurus-atlas:0.30.0" as present

// Its layers (year, from, to: the years each stands for) and the past states' names (their
// keys, the years that have them: a refusal says so)
#let history = atlas-unpack(read("history.cbor", encoding: none))
// A layer's file and its rings: each ring stored once in its period's table, the file naming
// that table ("rings") and giving each ring as its index there (tools/atlas.py's shared_rings: a
// state's outline unchanged from one year to the next stored once)
#let layer-file(name) = {
  let data = atlas-unpack(read("borders/" + name + ".cbor", encoding: none))
  let rings = atlas-unpack(read("borders/" + data.remove("rings") + ".cbor", encoding: none))
  (data, rings)
}
// (each ring put back by a loop: a function or a closure given the table, as
// .map(i => rings.at(i)), has Typst hash the whole table at each call, a second more a map)
#let past-borders = (
  years: history.years,
  // (by a function, as notosaurus-atlas's atlas, its data.typ: a dictionary given to a function
  // is hashed at each call, a function once)
  states: () => history.states,
  // (a layer's states, each with its rings again, in arcs: the table's, "arcs", which the
  // present's map reads back)
  layer: year => {
    let (data, table) = layer-file(str(year))
    for (code, state) in data.countries {
      if "r" not in state { continue }
      let back = ()
      for i in state.r { back.push(table.rings.at(i)) }
      data.countries.at(code).r = back
    }
    data.arcs = table.arcs
    data
  },
  // (a layer's coarse outlines by code, each its rings again)
  coarse: year => {
    let (data, rings) = layer-file(str(year) + "-coarse")
    for (code, indices) in data.countries {
      let back = ()
      for i in indices { back.push(rings.at(i)) }
      data.countries.at(code) = back
    }
    data.countries
  },
)

// notosaurus-atlas's map, `year` drawing the states of then (from 1815 to 1991)
#let map = present.map.with(borders: past-borders)
