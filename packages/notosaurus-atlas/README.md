# notosaurus-atlas

A ready-made school atlas for Typst: `map()` draws a geographic map of today's world from names
only — countries, cities, regions, rivers, reliefs, waters, groups with a legend, zones, values,
sea and land routes, flows, polar views, insets — its labels placed, a name it lacks refused with
the nearest it has. Made for [Notosaurus](https://github.com/cchabanois/notosaurus).

```typ
#import "@preview/notosaurus-atlas:0.20.0": map

#map(countries: ("France",), regions: ("Bretagne",), cities: ("Paris", "Nantes"), rivers: ("Loire",))
```

A map of a past year (1815 to 1991) is [notosaurus-atlas-history](https://github.com/cchabanois/notosaurus-atlas/tree/main/packages/notosaurus-atlas-history)'s:
its map is this one, given the borders of then.

## Licence

`MIT AND Unicode-3.0`: the code (`lib.typ`) under the MIT License (`LICENSE`); the data from
Natural Earth (public domain) and Wikidata (CC0), the countries' usual names from Unicode CLDR
(Unicode License v3, `LICENSE-CLDR`). `NOTICE` says which file is under what. Versions up to
0.19.0 (one package, then) were AGPL-3.0-or-later.

Source, build and tests: https://github.com/cchabanois/notosaurus-atlas
