# notosaurus-atlas-history

The borders of a past year for [notosaurus-atlas](https://github.com/cchabanois/notosaurus-atlas/tree/main/packages/notosaurus-atlas)'s map: from the
Congress of Vienna to the end of the Cold War (1815 to 1991), in eleven layers, each standing for
the years around it (1914's from 1914 to 1918, 1960's from 1949 to 1974…). Its `map` is
notosaurus-atlas's, the same in every way, with `year` drawing the states of then: their borders,
their names, the colonies with their empire.

```typ
#import "@preview/notosaurus-atlas-history:0.20.0": map

#map(year: 1914, groups: (
  (name: "Triple Entente", countries: ("France", "Royaume-Uni", "Russie")),
  (name: "Triple Alliance", countries: ("Allemagne", "Autriche-Hongrie", "Italie")),
))
#map(year: 1960, countries: ("RDA", "RFA"), cities: ("Berlin",))
```

It imports notosaurus-atlas at the same version.

## Licence

`MIT AND GPL-3.0-only`. The code (`lib.typ`) is under the MIT License (`LICENSE`). The borders
(`borders/`) come from OpenHistoricalMap (CC0), the land it leaves to no state from André
Ourednik's [historical-basemaps](https://github.com/aourednik/historical-basemaps), under the GNU
General Public License v3 (`LICENSE-historical-basemaps`), the states' names from Wikidata (CC0).
The borders are derived from GPL-3.0 data, so they are under the GPL-3.0 too, and **a map drawn
of a past year reproduces them**. `NOTICE` says which file is under what.

Source, build and tests: https://github.com/cchabanois/notosaurus-atlas
