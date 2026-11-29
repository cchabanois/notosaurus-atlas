# notosaurus-atlas

A ready-made school atlas for Typst: `map()` draws a map of today's world from names only, never
a coordinate or an outline.

You name the countries, cities, regions, rivers, reliefs and waters. The atlas has the places.
The map frames them, colours them, places their names and draws the legend. Names can be in
English, French, German, Spanish, Italian or Portuguese. A name it lacks stops the map, and the
error names the places it has nearest. The map never guesses.

Made for [Notosaurus](https://github.com/cchabanois/notosaurus), it works in any Typst document.
The [manual](https://cchabanois.github.io/notosaurus-atlas/manual.pdf) teaches every parameter with a map drawn for each,
and the [gallery](https://cchabanois.github.io/notosaurus-atlas/gallery.html) shows every example
with its code.

## Examples

A country, its cities and its rivers:

![France with eight cities and four rivers](examples/france.png)

```typ
#import "@preview/notosaurus-atlas:0.21.0": map
#set page(width: auto, height: auto, margin: 6pt)

#map(
  countries: ("France",),
  cities: ("Paris", "Lyon", "Marseille", "Toulouse", "Bordeaux", "Nantes", "Strasbourg", "Lille"),
  rivers: ("Seine", "Loire", "Garonne", "Rhône"),
)
```

Reliefs and waters:

![Italy with the Alps, the Apennines and four seas](examples/italy-reliefs-waters.png)

```typ
#map(
  countries: ("Italy",),
  reliefs: ("Alps", "Apennines"),
  waters: ("Adriatic Sea", "Tyrrhenian Sea", "Ionian Sea", "Ligurian Sea"),
  cities: ("Rome", "Milan", "Naples"),
)
```

Groups, each in its own colour, with a legend:

![The European Union's founders and its other members](examples/european-union.png)

```typ
#map(
  groups: (
    (name: "Founders (1957)", countries: ("France", "Germany", "Italy", "Belgium", "Netherlands", "Luxembourg")),
    (name: "Joined later", countries: ("Spain", "Portugal", "Ireland", "Denmark", "Greece", "Austria",
      "Sweden", "Finland", "Poland", "Czechia", "Slovakia", "Hungary", "Slovenia", "Croatia",
      "Romania", "Bulgaria", "Estonia", "Latvia", "Lithuania", "Cyprus", "Malta")),
  ),
  cities: ("Brussels", "Strasbourg"),
)
```

A sea route. The map works out its way over the sea, round Africa here:

![Vasco da Gama's route from Lisbon to Calicut](examples/vasco-da-gama.png)

```typ
#map(routes: (
  (name: "Vasco da Gama (1497–1498)", places: ("Lisbon", "Cape of Good Hope", "Mombasa", "Calicut"), by: "sea"),
))
```

Proportional circles. Here the numbers are the UN's (World Urbanization Prospects 2018), given
with the map:

![The largest cities of the Americas sized by their population in 2018](examples/megacities.png)

```typ
#map(
  values: ("São Paulo": 21.7, "Mexico City": 21.6, "New York": 18.8, "Buenos Aires": 15.0,
    "Rio de Janeiro": 13.3, "Los Angeles": 12.5, "Bogotá": 10.6, "Lima": 10.4),
  unit: "million people",
)
```

`population("Tokyo", "Delhi")` gives the atlas's own figures instead, as a dictionary for
`values`. They are Natural Earth's (`POP_MAX`, 5.1.2): urban areas circa 2010. For the 500 or so
largest, these are the UN's World Urbanization Prospects (2007 revision) estimates; for the
others, LandScan-derived. Import it with the map:
`#import "@preview/notosaurus-atlas:0.21.0": map, population`.

A country's far lands, each in an inset:

![France with its overseas départements in insets](examples/france-overseas.png)

```typ
#map(
  countries: ("France", "Guadeloupe", "Martinique", "Guyane", "La Réunion", "Mayotte"),
  cities: ("Paris", "Cayenne"),
)
```

The [examples folder](examples/) has more: regions, flows, a polar view, names in German.

## Quick start

The package is not on Typst Universe yet. Download `notosaurus-atlas-0.21.0.tar.gz` from the
[releases](https://github.com/cchabanois/notosaurus-atlas/releases) and unpack it as a local package
in `{data-dir}/typst/packages/preview/notosaurus-atlas/0.21.0/`. On Linux, `{data-dir}` is
`~/.local/share`. [Typst's local packages](https://github.com/typst/packages#local-packages)
gives it for other systems. Then:

```typ
#import "@preview/notosaurus-atlas:0.21.0": map

#map(countries: ("Spain",), cities: ("Madrid", "Barcelona", "Seville"))
```

## Parameters

Every parameter is optional; a map needs at least one place to show.

| Parameter | What it takes | What it draws |
| --- | --- | --- |
| `countries` | names or three-letter ISO codes (`"Spain"`, `"Espagne"`, `"ESP"`), or a part of the world (`"East Asia"`) | the countries in white, framed; their names when there are two or more |
| `cities` | names (`"Seville"`, `"Séville"`), former names (`"Leningrad"`), `"Name, Country"` when several share a name | a red dot each, capitals in bold |
| `regions` | a shown country's first-level divisions (a US state, a French département) or their groups (a French région, a UK nation) | coloured |
| `rivers`, `reliefs`, `waters` | names: rivers; mountains, deserts, plains, peninsulas, islands; oceans, seas, gulfs, straits, canals, lakes | blue lines; tinted areas; a ring when too small to see |
| `groups` | `(name: …, countries: …, regions: …)`; at most 8 groups and zones together | each in its own colour, named in the legend |
| `zones` | `(name: …, countries: …, regions: …, places: …, around: …)` | an outlined, tinted area named in the legend |
| `values`, `unit` | `("Tokyo": 37.4, …)`, your numbers or `population(…)`'s; the legend's unit | proportional circles on the cities |
| `routes` | `(name: …, places: (…), by: "sea" or "land")` | an arrowed line; by sea it finds its way over the water |
| `flows` | `(from: …, to: …, kind: …, value: …, label: …)` | curved arrows, one colour for each kind, as wide as their value |
| `points`, `lines` | `(name: …, at: (lat, lon))`; `(name: …, through: (…), style: "wall")` | what the atlas lacks, by coordinates |
| `icons`, `icon` | `(icon: "harbor", at: "Rouen", label: …)`; the function drawing an icon | icons at places, in the legend |
| `frame` | a continent, a part of the world, a country, a region, a sea | the map cut to it |
| `pole` | `"north"` or `"south"` | a map centred on the pole |
| `names` | `auto`, `true`, `false` | the countries' names: `auto` when two or more are shown; `true` also names the grouped ones |
| `labels` | `true`, `false` | every name on the map, or none |
| `insets` | `auto`, `false` | far lands in insets, or where they lie |
| `width`, `height` | lengths (`8cm`, `7cm`) | the most room the map takes |

A map of a past year (`year: 1914`) is drawn by
[notosaurus-atlas-history](https://github.com/cchabanois/notosaurus-atlas/tree/main/packages/notosaurus-atlas-history),
whose `map` is this one with the borders of that year.

## Data and licences

The package is under `MIT AND Unicode-3.0`:

- The code (`lib.typ`) is under the MIT License (`LICENSE`).
- The countries' outlines, cities, regions, rivers, reliefs and waters come from
  [Natural Earth](https://www.naturalearthdata.com/), which is in the public domain.
- The places of history lessons, the straits and the names of regions and nations come from
  [Wikidata](https://www.wikidata.org/) (CC0).
- The countries' usual names come from [Unicode CLDR](https://cldr.unicode.org/), under the
  Unicode License v3 (`LICENSE-CLDR`).

`NOTICE` says which file is under what. Versions up to 0.19.0 (one package then) were
AGPL-3.0-or-later.

Source, build and tests: https://github.com/cchabanois/notosaurus-atlas
