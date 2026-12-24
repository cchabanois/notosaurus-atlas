// The manual of notosaurus-atlas: every map in it drawn as it is read, by the code beside it
// (tools/docs.py manual; tests/test_docs.py checks each refusal it quotes against Typst's own
// message). notosaurus-atlas-history's is docs/manual-history.typ; their style
// docs/manual-style.typ
#import "@preview/notosaurus-atlas:0.31.0": map, population, atlas-icon, map-icons
// (a package of another's: flagada, its flags as a point's icons, @icons; downloaded by Typst)
#import "@preview/flagada:1.0.1": flag
#import "manual-style.typ": manual, refusal, parameter, natural-earth-credit, natural-earth-logo
#import "manual-style.typ" as style
#let version = "0.31.0"
#let history-manual = "https://cchabanois.github.io/notosaurus-atlas/manual-history.pdf"
#let example = style.example.with(scope: (map: map, population: population, flag: flag))

#show: manual.with(
  package: "notosaurus-atlas",
  tagline: [School maps for Typst, drawn from names only],
  version: version,
  cover: grid(columns: 2, column-gutter: 14pt, align: horizon,
    map(countries: "France", cities: ("Paris", "Lyon", "Marseille", "Bordeaux"), rivers: ("Seine", "Loire", "Rhône"),
      width: 7cm, height: 7cm),
    map(frame: "Europe", width: 7cm, height: 7cm, groups: (
      (legend: "Founders", countries: ("France", "Germany", "Italy", "Belgium", "Netherlands", "Luxembourg")),
      (legend: "1973", countries: ("United Kingdom", "Ireland", "Denmark")),
    )),
  ),
)

= Introduction

notosaurus-atlas is a ready-made school atlas for Typst. Its one function, `map`, draws a
geographic map from names only. You never give it an outline, a coordinate or a position: the
atlas has the places, and the map frames them, colors them, places their names so that they
do not overlap, and draws its legend.

#example(```typ
#map(
  countries: ("Spain", "Portugal"),
  cities: ("Madrid", "Lisbon", "Barcelona", "Seville"),
  rivers: ("Tagus", "Ebro"),
)
```)

It comes as two packages, built together at one version:

- *notosaurus-atlas* draws today's world. Its licence is `MIT AND Unicode-3.0 AND CC0-1.0`.
- *notosaurus-atlas-history* draws the same map with the borders of a past year, from 1815 to
  1991. Its `map` is notosaurus-atlas's, given those borders and a `year`; it has a
  #link(history-manual)[manual of its own], about the past only: this one teaches every other
  parameter.

The atlas was made for #link("https://github.com/cchabanois/notosaurus")[Notosaurus], which turns
a lesson into flashcards: its AI writes a figure's names, and this atlas draws the map. That is
why the map never guesses: a name it does not know stops the document with a message saying
what it has nearest (@refusals), so that the next try is right.

== Installing

notosaurus-atlas is on Typst Universe: importing it is enough, Typst downloads it.
notosaurus-atlas-history is not on Typst Universe yet. To use it, or to use notosaurus-atlas
offline or at a release not on Typst Universe yet, download the archives of a
#link("https://github.com/cchabanois/notosaurus-atlas/releases")[release] and unpack each as a
local package, in `{data-dir}/typst/packages/preview/<name>/<version>/`. On Linux `{data-dir}`
is `~/.local/share`; #link("https://github.com/typst/packages#local-packages")[Typst's packages]
give it for other systems.

```sh
dir=~/.local/share/typst/packages/preview
mkdir -p $dir/notosaurus-atlas/0.31.0 $dir/notosaurus-atlas-history/0.31.0
tar -xzf notosaurus-atlas-0.31.0.tar.gz -C $dir/notosaurus-atlas/0.31.0
tar -xzf notosaurus-atlas-history-0.31.0.tar.gz -C $dir/notosaurus-atlas-history/0.31.0
```

Then import one of them, not both:

- For maps of today's world only, import *notosaurus-atlas*.
- For maps of past years, import *notosaurus-atlas-history* (its
  #link(history-manual)[manual]). Its `map` replaces the atlas's and draws today's world too: a
  document needs no other import.

```typ
#import "@preview/notosaurus-atlas:0.31.0": map           // today's world
#import "@preview/notosaurus-atlas-history:0.31.0": map   // today's world and past years
```

Both packages also export `population` (@circles), and `atlas-icon` and `map-icons`, the map's
icons and their words (@all-icons).

A map is a block, like an image: put it in a figure, a grid, a page of its own. The examples of
this manual are compiled on a page as large as the map
(`#set page(width: auto, height: auto, margin: 6pt)`); the map's text takes the document's font.

== How a map is made

+ Each place is found in the atlas by its code (the safest, @codes) or by its name in any of six
  languages. Its label is written in the document's language (@languages).
+ The map is framed on what it is about: the countries, regions, groups, zones, cities, routes,
  flows, points and lines asked; else on the rivers and reliefs; else on the waters. A tenth is
  added around, and the frame is never a thin strip, so that the neighbours show.
+ What is around is drawn gray, cut to the frame. Countries asked are white with a dark outline;
  the sea is pale blue.
+ Names are placed where they do not overlap one another, and never cut by the frame. Places too
  close to be told apart are enlarged in an inset, in a corner of the map or under it (@zoom).
  The legend under the map says what the groups, zones, routes, kinds of flows, lines, icons and
  circles are.

Every parameter is optional, but a map shows at least one place. The sections that follow take
them in turn; @summary sums them up in a table.

= Places

== Naming places: codes first <codes>

A name can be ambiguous: Georgia is a country and a US state, Brest a French port and a city of
Belarus, Córdoba a city of Spain and one of Argentina. A code never is. The safe way to name a
place is by its code, and the map still writes the place's name, in the document's language:

#table(
  columns: (auto, 1fr, auto),
  table.header[Place][Its code][Example],
  [a country], [ISO 3166-1, three letters or two], [`"DEU"`, `"DE"`],
  [a region], [ISO 3166-2], [`"FR-BRE"`, `"US-TX"`, `"DE-BY"`],
  [a city], [its Wikidata item, or its name with its country's code after a comma],
  [`"Q1726"`, `"Munich, DE"`],
)

Names are a convenience: in any of the six languages, as an atlas writes them (`"Allemagne"`,
`"Germany"`, `"Deutschland"`). The examples of this manual mostly use names, for reading's sake.

#example(```typ
#map(
  countries: "US",
  regions: ("US-GA", "US-FL", "US-AL"),
  cities: ("Atlanta, US", "Q37043"),
  width: 6cm,
)
```)

In `countries`, `"Georgia"` is the country; in `regions`, among the United States', the state:
`"US-GA"` says which either way. Q37043 is Wikidata's item for Tallahassee.

== Countries <countries>

#parameter("countries") takes a list of names. Each is a country's usual name in English, French,
German, Spanish, Italian or Portuguese (Unicode CLDR's), its name in Natural Earth, or its
ISO code, three letters or two: `"Germany"`, `"Allemagne"`, `"Deutschland"`, `"DEU"` and `"DE"`
are one country.
A single name can be given without a list. The countries are drawn white and the map is framed on
them. When two or more are asked, each is named on its land, or beside it with a line when it is
too small.

A country's land is Natural Earth's, as its government holds it, but where the United Nations
recognise it to another: Crimea and Sevastopol are Ukraine's, Western Sahara is whole, the Golan
Heights are Syria's, East Jerusalem is Palestine's; their towns and regions with them.

#example(```typ
#map(countries: ("Chile", "Argentina"), width: 6cm)
```)

A part of the world stands for its countries: `"East Asia"`, `"Latin America"`, `"Maghreb"`,
`"Western Europe"`, `"Southeast Asia"`, `"Middle East"`… (the United Nations' regions, in the
six languages, and a few names of usage). The countries are shown, but not named one by one
unless `labels: (countries: true)` is given (@names).

#example(```typ
#map(countries: "Maghreb", width: 6cm)
```)

Some lands are places of their own in the atlas, though they belong to a country: France's
overseas départements, Hawaii, the Canary Islands, Svalbard, Greenland… Asked with their
country, they are drawn in insets under its map (@insets).

== Cities <cities>

#parameter("cities") puts a red dot on each city, its name beside it; a capital's name is in bold.

The atlas has some 7,400 cities: every one of Natural Earth's populated places, the capitals
(The Hague, Kyoto), the first-level divisions' capitals (a French région's, a US state's, a
province's: Rennes, Sacramento), the largest cities and the towns a lesson names however small
(Versailles, Calais, Inverness). It also has some 150 places and sites of history lessons that
Natural Earth lacks or names otherwise, from Wikidata: Troy, Carthage, Aix-la-Chapelle, Verdun,
Austerlitz, Wittenberg, Ðiện Biên Phủ…

A city is found by its name in any of the six languages (`"Seville"`, `"Séville"`,
`"Sevilla"`), and by a former name (`"Leningrad"`, `"Stalingrad"`, `"Peking"`). A former town
that is a place of its own keeps its own dot: `"Constantinople"`, `"Lutèce"`.

#example(```typ
#map(
  cities: ("Constantinople", "Leningrad", "Lutèce"),
  width: 6cm,
)
```)

The name is written as you give it. When several cities share it, the map takes the one in a
country shown, else a place of history lessons, else the most populated. Add its country after
a comma to choose:

#example(```typ
#map(
  cities: ("Tripoli, Lebanon", "Tripoli, Libya"),
  width: 7cm,
)
```)

The label leaves off what follows the comma: both read "Tripoli" (with `lang: none`, as written,
@languages). The country can be its code too (`"Tripoli, LB"`).

On a map of some countries, a city is looked for in them first. A name the atlas has only far
from them is refused rather than taken: on a map of France, `"Minsk"` stops the map and says to
write `"Minsk, BY"` if that one is meant. A neighbour's city stays (London or Geneva beside
France), and on a map of no country any city is found. A city the atlas lacks stops the map too
(@refusals); a place it lacks altogether can still be drawn by its coordinates (@points).

The largest cities need no names: `(largest: 5)` draws the atlas's five most populated of the
map's countries (shown, grouped or in a zone), `(largest: 3, each: true)` each one's three. It
goes alone (`cities: (largest: 5)`) or among cities named (`cities: ("Brest", (largest: 4))`), a
city both named and among the largest drawn once. A map of a past year names its cities.

#example(```typ
#map(
  countries: ("Spain", "Portugal"),
  cities: (largest: 3, each: true),
  width: 6cm,
)
```)

== Regions <regions>

#parameter("regions") colors regions of the countries shown. A region is one of a country's
first-level divisions (a US state, a French département, a German Land…), or a group of them
that Natural Earth gives (a French région) or Wikidata (the nations of the United Kingdom:
Scotland, Wales…). The country's other regions are outlined.

#example(```typ
#map(
  countries: "United Kingdom",
  regions: ("Scotland", "Wales"),
  cities: ("London", "Edinburgh", "Cardiff"),
  width: 6cm,
)
```)

A region is looked for only among the countries shown: its country goes in `countries` (or in a
group, @groups). Each country's regions are a file of their own, read only when a map asks for
a region of that country (@performance).

== Rivers, reliefs and waters <natural>

#parameter("rivers") draws rivers as blue lines, named along them. #parameter("reliefs") tints
mountains, deserts, plains, peninsulas and islands; #parameter("waters") tints oceans, seas,
gulfs, bays, straits, canals and lakes. Each takes one name alone as `countries` does:
`rivers: "Loire"`.

When a name is shared, the one on the countries shown is taken, the largest first. A river is
found by its names in the six languages (Wikidata's for the rivers Natural Earth names in English
alone: "Irtych", "Douro", "Dniestr") and written in the page's. A lake is found bare or with its
word for lake, as a lesson writes it: `"Tchad"`, `"lac Tchad"`, `"Lake Chad"`; `"lac de Garde"`,
`"lago di Garda"`.

The rivers are Natural Earth's world rivers, Europe's smaller ones, North America's of 200 km or
more and Australia's; a river that runs only in the rains (Australia's Cooper Creek) is dashed. A
relief or a water too small to see is ringed instead. A water in several parts (an ocean's north
and south) is drawn whole.

Every map draws the lakes and reservoirs (Natural Earth's 1:50m lakes, and its 1:10m ones of
100 km² or more: the Volga's, the Tagus's). A river runs into them and out of them, its line
never broken where it crosses one the map doesn't draw. A lake a river drawn crosses is drawn as
its water, outlined in its blue: a thin reservoir reads as the river's course.

A map of a past year draws a reservoir only from the year it was filled (Natural Earth's, else
Wikidata's: the Volga's, the Dnieper's, Lake Nasser), the river's course before. A lake a dam
only raised, or a reservoir of no known year, is drawn on every map.

#example(```typ
#map(
  countries: "Italy",
  reliefs: ("Alps", "Apennines"),
  waters: ("Adriatic Sea", "Tyrrhenian Sea"),
  rivers: "Po",
  width: 6.5cm,
)
```)

A peak is a relief at a point: a ▲ in the reliefs' brown, its name beside it. A volcano's is red
with its top cut (its crater, told apart in black and white too). The peaks are Natural Earth's
(some 630: Mont Blanc, Everest, Kilimanjaro, Fuji) and those a lesson names that it lacks
(Stromboli, Mount St. Helens, the puy de Dôme), each found with its word for mountain or without
(`"Etna"`, `"mont Etna"`, `"Mount Etna"`, `"Everest"`, `"mont Everest"`). Whether a peak is a
volcano is Wikidata's say (a volcano or a volcanic landform: Vesuvius, Krakatoa's caldera).

A landform Natural
Earth draws no outline for (the Paris and Aquitaine basins, the Armorican Massif, the Po Valley,
the Camargue, the Cotentin, the Sologne, the Morvan, the Black Forest…) is its name alone, at its
place as Wikidata gives it: never an outline guessed. A peak's or a landform's name is always
written: nothing else shows it.

#example(```typ
#map(
  countries: "France",
  reliefs: ("Massif armoricain", "Bassin parisien",
    "Bassin aquitain", "Alpes", "mont Blanc",
    "puy de Dôme"),
  width: 6.5cm,
)
```)

Without countries, regions, cities or anything else to frame, the map is framed on its rivers
and reliefs; with waters alone, on the smallest of them. A river, relief or water whose place is
out of the frame pulls the frame to it, so that its name has room.

#example(```typ
#map(rivers: "Nile", reliefs: "Sahara", width: 6cm)
```)

The atlas has some 1,900 rivers (Natural Earth's world rivers, with Europe's, North America's and
Australia's), 1,000 reliefs outlined and 670 at a point (peaks, volcanoes, landforms) and 950 waters, some 630 of them lakes and reservoirs, the sea's main straits, channels and canals among them (from Wikidata: the Strait of
Hormuz, the Bosporus, the English Channel, the Suez and Panama canals…).

= Colors and legends

== Groups <groups>

#parameter("groups") colors countries or regions by group, one color each, and names each group
in the legend. A group is a dictionary: its `legend`, what the legend says of it, and its
`countries`, its `regions`, or both (a list, or one name alone: `countries: "Spain"`).
Countries in a group need not be in `countries`: the map is framed on the groups too, weighed
with the cities and the other areas: a land far larger than all the rest together (Russia beside
Europe's countries; France beside Paris and Versailles alone) is framed on its part nearest
them. A country belongs to one group at most.

#example(```typ
#map(groups: (
  (legend: "Benelux", countries: (
    "Belgium", "Netherlands", "Luxembourg")),
  (legend: "Nordic Council", countries: ("Denmark",
    "Norway", "Sweden", "Finland", "Iceland")),
), width: 6.5cm)
```)

The colors are Okabe and Ito's, told apart by readers who see colors differently, then a
purple and a gray. There are ten: a map takes at most ten groups and zones together.

Each group
takes the next one left, in their order, unless its #parameter("color") names one: `"orange"`,
`"blue"`, `"green"`, `"pink"`, `"red"`, `"yellow"`, `"sky blue"`, `"brown"`, `"purple"` or
`"gray"` (`"grey"` too; any case), the lesson's own colors. A zone, a route and a kind of flow
take a `color` too. Two groups or zones never share a color, nor two routes or kinds of flows;
another color than these ten is refused (a name always reads on them, and every one is told
apart).

#example(```typ
#map(groups: (
  (legend: "Allies", countries: ("France",
    "United Kingdom"), color: "blue"),
  (legend: "Axis", countries: ("Germany",
    "Italy"), color: "red"),
), width: 5.5cm)
```)

A region in a group is one of a country shown or grouped:

#example(```typ
#map(countries: "Germany", groups: (
  (legend: "Former East Germany", regions: (
    "Brandenburg", "Mecklenburg-Western Pomerania",
    "Saxony", "Saxony-Anhalt", "Thuringia", "Berlin")),
), width: 5.5cm)
```)

On a map of a past year, a group can also take an `empire`: a state and every land it ruled that
year (notosaurus-atlas-history's #link(history-manual)[manual]).

For a page printed in black and white, #parameter("print") `"bw"` (`"color"` by default; `"colour"`, the British spelling, taken too) gives each group and zone a black
pattern in place of its color (lines at their own angle, a grid, crosses, dots), the legend's
samples too: in gray, two colors can read the same; two patterns never do.

#example(```typ
#map(print: "bw", groups: (
  (legend: "Founders", countries: (
    "France", "Germany", "Italy",
    "Belgium", "Netherlands", "Luxembourg")),
  (legend: "1973", countries: (
    "United Kingdom", "Ireland", "Denmark")),
), width: 5.5cm)
```)

== Zones <zones>

#parameter("zones") draws an area that is no country nor region: a basin, a country's emptiest
part, a megalopolis. A zone is outlined, tinted, and its `legend` says what it is. It is made of the
`countries` or `regions` it covers, of the cities it spans (`places`: a rounded outline around
them), or of its own outline (`around`: three points or more, each `(latitude, longitude)`).

#example(```typ
#map(zones: (
  (legend: "Blue Banana", places: ("London",
    "Amsterdam", "Cologne", "Frankfurt", "Basel",
    "Milan")),
), cities: ("London", "Milan"), width: 5.5cm)
```)

A zone can also be a shape of your own, from a GeoJSON file (a range, a site, an area of the
lesson, drawn in a GIS or found as open data): `shape: json("area.geojson")`, the document
reading its file. The map is framed on it as on any zone. A file of many thousand points draws
slowly: simplify it first (a school map needs a few hundred).

The file is a FeatureCollection, a Feature or a geometry; its Polygons and MultiPolygons are
read, their holes left empty. Its coordinates are longitudes then latitudes in degrees (WGS 84,
EPSG:4326), as GeoJSON writes them. A file in a projection's meters (Lambert-93, Web Mercator,
as a GIS may export it), or whose `crs` says another system, is refused, said: export it in
WGS 84 (QGIS: Export, CRS EPSG:4326; `ogr2ogr -t_srs EPSG:4326`).

#example(```typ
#map(
  countries: "France",
  cities: ("Bordeaux", "Toulouse"),
  zones: ((legend: "Landes forest",
    shape: json("landes.geojson")),),
  width: 5.5cm,
)
```)

A file of several areas (climates, cultural areas, a country's former provinces) makes a zone
each with `key`, one of its features' properties: `(shape: json("areas.geojson"), key: "name")`
is a zone for each value of `name`, in the order the file first gives them, its legend that
value; the features sharing a value are one zone. Each zone's color is the map's choice: a zone by
`key` takes no `legend` nor `color` of its own. A feature without that property is refused, said
with the properties it has.

Below, the hearts of metropolitan France's eight national parks, as
Parcs nationaux de France publishes their outlines (`docs/national-parks.geojson`, made by
`tools/docs_geojson.py`; Licence Ouverte 2.0).

#example(```typ
#map(
  countries: "France",
  zones: ((shape: json("national-parks.geojson"),
    key: "name"),),
  width: 6cm,
)
```, beside: false)

== Circles <circles>

#parameter("circles") sizes cities by a number: proportional circles, their area as the value. It
is `(values: …, unit: …)`: `values` a dictionary from a city's name to its value, the cities valued
shown whether in `cities` or not; `unit` what the values are, as the legend writes it. The legend
shows the largest value's circle and a round one below it.

The values are yours, with their source. Below are the UN's figures for the largest urban
agglomerations in 2018 (UN DESA, _World Urbanization Prospects: The 2018 Revision_), rounded
to a tenth of a million:

#example(```typ
#map(
  circles: (values: ("São Paulo": 21.7,
    "Mexico City": 21.6, "New York": 18.8,
    "Buenos Aires": 15.0, "Lima": 10.4),
  unit: "million people"),
  width: 6cm,
)
```)

The atlas has a population for each of its cities, and #parameter("population") gives them by
name, as a dictionary for `circles`' `values`: `population("Tokyo", "Delhi")`. They are each
city's urban area in millions, rounded to a tenth, from Natural Earth's populated places (5.1.2,
`POP_MAX`), and they date from *circa 2010*. For the 500 or so largest urban areas they are the
UN's _World Urbanization Prospects_ (2007 revision) estimates, taken by Natural Earth in 2010;
for the others they are derived from LandScan. Write a newer source's numbers when the map needs
today's.

A name cities of several countries share (Hyderabad, Valencia, London) is refused by
`population()`, which knows no map's countries: write the one meant with its country,
`population("Hyderabad, PK")`, and the map draws that very city. A value under another name of a
city in `cities` ("Séville" for "Seville") is that city's: one dot, one circle.

In every language that writes a decimal comma (`#set text(lang: …)`: French, German, Spanish,
Italian, Portuguese, Dutch, Polish, Russian, the Nordic languages and some forty more), the
legend writes one; a point otherwise. The language decides, not the region: Mexico's Spanish
gets a comma too.

#example(```typ
#set text(lang: "fr")
#map(
  countries: "France",
  circles: (values: population("Paris", "Lyon",
    "Marseille", "Toulouse", "Nantes"),
  unit: "millions d'habitants"),
  width: 6cm,
)
```)

`values: "population"`, which earlier versions took, is refused, with its message pointing to
`population()` (@refusals).

== Shades <shades>

#parameter("shades") colors each country or region by its value, in classes from light to dark:
a choropleth (density, wealth, a share). It is `(values: (…), unit: "…")`, each country's or
region's value (a region of a country shown), the unit as the legend writes it. A country is in a
group or has a shade, not both.

The classes are four by default, of about as many places each, their bounds rounded to two
figures. `classes: 2` to `9` sets how many, and `breaks: (50, 100, 200)` the bounds themselves,
the lesson's own.

The shades turn from pale yellow to orange, red and dark brown, so that nine classes differ in
hue as well as in lightness. The legend gives the unit and each class's bounds; a place without a
value stays white. In black and white (`print: "bw"`) the classes are grays, six at most: grays
further apart than that are not told apart.

The places shaded can be areas of your own, from a GeoJSON file (intercommunalities, cantons,
catchments, constituencies): `shape: json("cantons.geojson")`, its polygons read as a zone's are
(@zones). Each feature is drawn in its class's shade, outlined thin, and the map is framed on
them.

Each feature's value is either the lesson's or its own. The lesson's is given by the feature's
name, `values: ("Lot": …, "Tarn": …)`, the name being its property `key` (`"name"` by default).
Its own is a property of it, `value: "density"` naming the property that holds it (`values` is
always a dictionary, as for countries). A feature without a value is not drawn; a name in
`values` that no feature has is refused, said with the names the features have.

Below, Brittany's
intercommunalities (EPCI), their outlines Etalab's of 2024 (IGN's ADMIN EXPRESS), their density
their municipal population (INSEE) over their area, as geo.api.gouv.fr served them on 14 December
2026 (`docs/brittany-intercommunalities.geojson`, made by `tools/docs_geojson.py`; Licence Ouverte 2.0).

#example(```typ
#map(
  shades: (
    shape: json("brittany-intercommunalities.geojson"),
    value: "density",
    unit: "inhabitants per km²",
  ),
  width: 6cm,
)
```, beside: false)

`center: 71.2` (`centre`, the British spelling, taken too) makes the classes diverge from a value: an average, zero, a threshold. The classes
under it are red, those over it blue, each darker the further it lies from it, a step as dark on
both sides; a class holding the center is pale. With `classes`, the center is one of the bounds
and the classes are shared between its two sides by how many places each has. In black and
white, the classes under the center are grays and those over it are lined grays.

#example(```typ
#map(shades: (
  values: ("France": 119, "Spain": 94,
    "Portugal": 112, "Italy": 196,
    "Germany": 233, "Belgium": 380,
    "Netherlands": 420, "Austria": 108,
    "Switzerland": 215, "Poland": 123),
  unit: "inhabitants per km²",
), width: 6cm)
```, beside: false)

#example(```typ
#map(shades: (
  values: ("France": 119, "Spain": 94,
    "Portugal": 112, "Italy": 196,
    "Germany": 233, "Belgium": 380,
    "Netherlands": 420, "Austria": 108,
    "Switzerland": 215, "Poland": 123),
  unit: "inhabitants per km²",
  classes: 6, center: 150,
), width: 6cm)
```, beside: false)

== Elevation <elevation>

`elevation: true` colors the land by its altitude, as a school atlas's relief map
does: under 200 m green, then 200 to 500 m, 500 to 1,000 m, 1,000 to 2,000 m, 2,000 to 3,000 m
and over 3,000 m from pale yellow to dark brown, the glaciers and ice sheets white. The legend
gives each class in the page's language (« Altitude : < 200 m … > 3 000 m »), and the glaciers
when the map shows some.

The countries shown are in their tints, outlined black; the countries around them in the same
tints, veiled lighter. In black and white (`print: "bw"`) the classes are
grays from light to dark.

#example(```typ
#set text(lang: "fr")
#map(
  countries: "France",
  rivers: ("Seine", "Loire", "Garonne", "Rhône"),
  reliefs: ("Alpes", "Pyrénées", "Massif central",
    "Jura", "Vosges"),
  elevation: true,
  width: 7cm,
)
```, beside: false)

The tints come from NOAA's ETOPO 2022 relief model (its grid of an arc minute, some 1.8 km),
smoothed then traced, and the ice from Natural Earth's glaciated areas. Each is cut to the
atlas's own coasts, so that a tint never runs into the sea.

A map draws the tints at its own scale. A world map or a pole's draws them lightly (its coasts
are the countries' coarse outlines), a continent's more finely, a country's more finely still. A
region's map, an island's or a small country's (one drawn on the countries' fine outlines) draws
them at the finest, on the model's own grid, its valleys and heights as its coasts are drawn: the
Monts d'Arrée over 200 m in Brittany, the Rhône's valley among the Alps.

#example(```typ
#set text(lang: "fr")
#map(
  countries: "France",
  frame: "Corse",
  cities: ("Ajaccio", "Bastia"),
  elevation: true,
  width: 5cm,
  height: 6cm,
)
```, beside: false)

The elevation is the land's color, so what colors the land by a meaning of its own is drawn by
its outline beside it: a region asked is outlined dark, not colored; a zone is its dashed line,
not tinted; a flow's end of several countries (`from: (places: …, name: "Maghreb")`) is outlined
in its flow's color, not filled; a relief (`reliefs: "Alpes"`) is its name alone, its own tint
left out (the altitude shows it). Groups and shades, whose colors are what they say, are refused
beside it:

#refusal(`#map(groups: ((legend: "A", countries: ("France", "Spain")),), elevation: true)`, `elevation colours the land by its altitude, groups by group: a tint would read as either; one or the other (a zone's dashed line, or a region's outline, beside the elevation)`)

#example(```typ
#map(
  frame: "Africa",
  reliefs: ("Atlas", "Ethiopian Highlands"),
  elevation: true,
  width: 7cm,
)
```, beside: false)

= Routes and flows

== Routes <routes>

#parameter("routes") draws journeys: a line with arrows from place to place, each route in its
color and named in the legend. A route is `(legend: …, places: (…), by: "sea")`; `by` is
`"sea"` (the default) or `"land"`. Its places, two at least, in their order, can be cities,
capes, canals, seas and straits, countries, islands or parts of the world.

By sea, the map works out the way over the water from each place to the next: the shortest one
along the atlas's sea ways (nodes off the coasts and over the open sea, each joined to those it
sees). It never crosses land, and keeps out of the polar ice unless a place of the route is
there. A sea route goes round Africa unless the Suez Canal is one of its places; likewise for
the Panama Canal.

A country is a place of a sea route when its own land reaches the sea, however short its coast
(Monaco, Slovenia). One with no coast is refused, however near the sea (Austria), and so is one
whose only shore is the Caspian's, a lake to the sea ways (Kazakhstan).

#example(```typ
#map(routes: (
  (legend: "Round the Cape", places: ("Lisbon", "Cape of Good Hope", "Calicut")),
  (legend: "Through Suez", places: ("Marseille", "Suez Canal", "Mumbai")),
), width: 8cm)
```, beside: false)

By land, the route goes straight from place to place, dashed:

#example(```typ
#map(routes: (
  (legend: "Silk Road", by: "land", places: (
    "Xi'an", "Samarkand", "Baghdad", "Antioch")),
), width: 7cm)
```)

The atlas's capes (110, from Natural Earth: the Cape of Good Hope, Cape Horn, Cape Agulhas…),
the Suez and Panama canals, which a sea route passes through when it names them, and the
straits are places a route can name.
Routes and kinds of flows together take at most ten colors.

== Flows <flows>

#parameter("flows") draws curved arrows from a place to another, as wide as their value. A flow is
a dictionary: `from` and `to` (a place each), `legend` (what the legend says of its legend: one
color for each), `value` (a number: the arrow's width, relative to the others), `label`
(written on the arrow). An end of several places is `(places: (…), name: "…")`, `name` the
region they make, written on the map; the arrow leaves from its place nearest the other end. A part of the
world the atlas has no place for (`"Latin America"`) is its countries, named as written.

#example(```typ
#map(flows: (
  (from: (places: ("Morocco", "Algeria",
   "Tunisia"), name: "Maghreb"), to: "France",
   legend: "Migrants", value: 3, label: "3"),
  (from: "Portugal", to: "France",
   legend: "Migrants", value: 1, label: "1"),
), width: 6cm)
```)

The values above are made up, for the example's sake. The map's frame always holds every route's
way and every flow's ends, and grows until the names of the places they pass fit in it.

= Your own places

== Points <points>

#parameter("points") marks places: one of the atlas's (`at: "Rouen"`, its dot and name), or one it
lacks by its coordinates, a site, a camp, a town (`at: (latitude, longitude)`, in degrees, north
and east positive, and its `name`, written beside it). A point can take an `icon` instead of its
dot and a `legend` saying what the icon stands for (@icons); a point at a country (`at: "France"`,
a name no city has) is its icon where the map names it, a flag on a country (@icons).

#example(```typ
#map(countries: "France", points: (
  (name: "Lascaux", at: (45.05, 1.17)),
  (name: "Chauvet", at: (44.39, 4.42)),
), width: 5.5cm)
```)

Points of your own can come from a GeoJSON file too (sites, stations, finds): `(shape:
json("sites.geojson"))` is a point by its coordinates for each of its Points (and each part of its
MultiPoints), named by its features' property `key`, `"name"` by default (a number is written
as one). An `icon` and a `legend` given are each point's; `key: none` leaves them unnamed, their
icon alone showing them. Below, the oppida Wikidata places in France (Q192601), on
14 December 2026 (`docs/oppida.geojson`, made by `tools/docs_geojson.py`; CC0).

#example(```typ
#map(
  countries: "France",
  points: ((shape: json("oppida.geojson"),
    key: none, icon: "castle",
    legend: "Oppida"),),
  zoom: false,
  width: 6cm,
)
```, beside: false)

== Lines <lines>

#parameter("lines") draws a line through points: a wall, a road, a railway, a front, a border of
your own. A line is `(name: …, through: ((lat, lon), "Paris", …), style: …)`, two points at least, in
their order, each a city of the atlas or its latitude and longitude; the line goes straight from one to
the next (the atlas has no roads nor railways), and #parameter("cities") marks the cities it passes. Its style is `"wall"`, `"road"`, `"rail"`, `"front"`, `"border"` or `"line"` (the default);
a named line is in the legend. Its `color` is one of the ten named (@groups), its style's own else.

A line can also follow a border: in place of `through`, `between` gives the places on each side of it,
a country, a region of a country shown, or a list of them. The line is drawn on the border the two sides
share, all along it, on the outline the map draws. Two sides that share none are refused. On a
map of a past year, the sides are the states of then.

#example(```typ
#map(
  countries: ("North Korea", "South Korea"),
  lines: ((
    name: "Demilitarized zone",
    style: "wall",
    between: ("North Korea", "South Korea"),
  ),),
  width: 6cm,
)
```)

In place of both, a line can be a shape of your own,
`shape: json("way.geojson")`: a GeoJSON's LineStrings and MultiLineStrings, each part a line of
that style, the legend naming it once; in WGS 84, as a zone's (@zones).

#example(```typ
#map(
  countries: ("France", "Belgium"),
  cities: ("Paris", "Verdun"),
  lines: ((
    name: "Western Front, 1916 (approximate)",
    style: "front",
    through: ((51.13, 2.75), (50.85, 2.88),
      (50.29, 2.78), (49.58, 3.0), (49.25, 4.03),
      (49.16, 5.38), (48.9, 5.54), (48.9, 6.05),
      (47.5, 7.15)),
  ),),
  width: 6cm,
)
```)

== Icons <icons>

A point's `icon` is drawn in place of its dot: `(at: …, icon: …, legend: …)`, where `icon` is an
English word (`"harbor"`, `"factory"`), `at` a city of the atlas, a country or `(latitude, longitude)`, and
`legend` what the legend says it stands for. The map has its own icons: 45 of Maki's (Mapbox, CC0), each named
by a few words (`"harbor"`, `"harbour"`, `"port"` are one), all of them in @all-icons.

#example(```typ
#map(countries: "France", points: (
  (at: "Marseille", icon: "harbor", legend: "Port"),
  (at: "Le Havre", icon: "port", legend: "Port"),
  (at: "Lyon", icon: "factory", legend: "Industry"),
  (at: (47.62, 1.52), icon: "castle", legend: "Château"),
), width: 5.5cm)
```)

A word naming none of them stops the map with the words there are. #parameter("icon-set") is the
function drawing them: `auto` (the default) for the map's own, or one of yours, called as
`icon-set(word, size: …)`; an icon yours draws as nothing (zero wide) leaves the place's dot.

#example(```typ
#let mine(word, size: 10pt) = box(width: size, height: size, radius: 2pt, fill: navy)
#map(countries: "France", icon-set: mine, points: (
  (at: "Marseille", icon: "anything", legend: "Mine"),
), width: 5.5cm)
```)

A point at a country is its icon where the map names it: a country's flag on it, here with
#link("https://typst.app/universe/package/flagada")[flagada]
(`#import "@preview/flagada:1.0.1": flag`), `icon-set` drawing each icon's word, the country's
two-letter code, as its flag; a thin edge, so that a white band shows on a white country.

#example(```typ
#let flags(word, size: 10pt) = box(
  stroke: 0.4pt + luma(140),
  flag(word, height: size * 1.1))
#map(
  countries: ("France", "Spain",
    "Italy", "Germany"),
  labels: (countries: false),
  icon-set: flags,
  points: (
    (at: "France", icon: "FR"),
    (at: "Spain", icon: "ES"),
    (at: "Italy", icon: "IT"),
    (at: "Germany", icon: "DE"),
  ),
  width: 5.5cm,
)
```)

= Framing and showing

== Frame <frame>

#parameter("frame") cuts the map to a place, whatever else it draws: a continent or a part of one,
a country, a region of a country shown, a sea. A part of the world (`"Eastern Europe"`) frames
it on its countries, one far larger than the others (Russia) on its part near them. Several names
frame the map on them all.

#example(```typ
#map(
  countries: "Egypt",
  rivers: "Nile",
  frame: "Africa",
  width: 6cm,
)
```)

== Projections <projection>

The map takes its projection from what it shows:

- A map of a country or a region is equirectangular: its longitudes shortened by the cosine of
  its middle latitude, true enough at that size.
- A large frame of the middle latitudes (Russia, Canada, the United States, Europe) is an Albers
  equal-area conic, as a school atlas draws them.
- Another continent (Africa, South America, Asia whole, Australia, South Asia) is drawn on
  Lambert's azimuthal equal-area, centred on its frame.
- The world is drawn on Equal Earth (Šavrič, Patterson and Jenny, 2018), as today's atlases draw
  it.
- What reaches a pole (Antarctica) is on none of them by itself: it is centered on its pole,
  azimuthal, as `pole` draws it (@pole).

The conic takes a frame of 20° of latitude and 30° of longitude at least (what is shown), its
middle between 20° and 75° north or south, its edges 10° off the equator. Each area is as large
as it is: a land of the north is never swollen beside one of the south, and shades and circles
are compared true. Its parallels are arcs, its meridians converge, and its standard parallels lie
a sixth of its latitudes in from its edges. Its grid and its parallels are drawn as such,
labelled where they meet the frame.

Lambert's azimuthal equal-area takes another continent: 30° of latitude and of longitude at
least (what is shown), less than the world, the conic not taking it. It is the projection
atlases and statistics draw a continent on (Europe's, EPSG:3035). Each area is as large as it is
too, and every direction from its middle is true; its meridians and parallels curve away from it.

Equal Earth takes the world: what is shown 200° of longitude wide at least. It is equal-area
too, its parallels straight, its meridians curving to the poles, the world an oval centered on
Greenwich, white beyond it.

#parameter("projection") asks one, on any frame but one centered on a pole:

- `"equirectangular"` draws a map as earlier versions did; what reaches a pole, it draws as a
  strip, as earlier versions did;
- `"albers"` a conic;
- `"lambert"` Lambert's azimuthal equal-area;
- `"equal-earth"` Equal Earth.

A small frame (a city, a small country) asked on one of them keeps the room the equirectangular
map gives it.

A few maps keep to the equirectangular. A world crossed by routes or flows framed across the
Pacific stays equirectangular. So does a map with a zoom asked by its places (refused with a
projection asked); a map's zoom found by itself (`zoom: auto`) is drawn on its projection, its
insets equirectangular. A route across the Pacific on Equal Earth's world is cut at the oval's
edge and goes on from the other.

The scale bar is true at the map's middle. The regional maps' finer outlines are drawn on the
equirectangular map only.

#example(```typ
#map(
  countries: "Canada",
  cities: ("Ottawa", "Vancouver"),
  grid: true,
  width: 7cm,
)
```, beside: false)

#example(```typ
#map(
  groups: (
    (legend: "BRICS", countries: ("Brazil",
      "Russia", "India", "China",
      "South Africa")),
  ),
  width: 9cm, height: 5cm,
)
```, beside: false)

== Polar views <pole>

#parameter("pole") centers the map on a pole: `"north"` or `"south"`. The map is then an azimuthal
equidistant projection (every point as far from the middle as it is from the pole), Greenwich
down for the north, up for the south, framed on what is shown down to 50° of latitude at most.
The polar circle is dashed.

#example(```typ
#map(
  pole: "south",
  countries: "Antarctica",
  waters: "Southern Ocean",
  width: 6cm,
)
```)

== Insets <insets>

A country asked with its far parts or lands (its overseas départements, its archipelagos across
the sea) gets its map, with each far one in an inset under it, named, at its own scale, its
cities, rivers, reliefs and waters in it. Each inset is half the map's width at most.

A city asked in a far part of a country shown (Cayenne with France) brings that part's inset too.
A far part like the country's main land, a state among its states (Alaska and Hawaii), is in its
inset whenever the country is shown, asked or not. A part the country's map nearly reaches
(Kaliningrad beside Russia) is drawn on it, in no inset.

#parameter("insets") is `true` (the default); `insets: false` draws them where they lie, on one
map. A map with routes, flows, groups, zones, circles, shades, points, lines, a frame, a year or
a pole is always one map.

#example(```typ
#map(
  countries: ("France", "Guadeloupe", "Martinique", "La Réunion"),
  cities: "Paris",
  width: 7cm,
)
```, beside: false)

== Zoom insets <zoom>

Places whose marks would cover one another at the map's scale (Paris, La Défense and Rungis on a
map of France; Naples, Pompeii and Vesuvius on Italy's) are enlarged in an inset. Two marks are
too close when their centers are nearer than their sizes. The inset's area is a rectangle on the
map, the inset's very extent in its proportions (one too small to see grown whole), drawn in the
inset's frame's own stroke. A letter beside it, A, then B, is placed as a name.

The inset lies in a corner of the map when one hides nothing it is about: no name, no mark, no
region or group asked, none of the countries shown's land (the sea, the land around). Two thin
lines then lead from the rectangle's corners to its own. Else it lies under the map, beside the
far lands' insets, in the same row (@insets). An inset is half the map's width at most, its
height three quarters of that and two fifths of the map's at most.

Its title says what it shows, after its letter, as a far land's does: « A · Île-de-France ». It
is the smallest region holding all its places, in the map's language, one whose name is none of
theirs (the province of Naples is « Naples »: Campania), else the region grouping them. When no
region holds them all (Brazzaville and Kinshasa, two countries), it is its most populated town's
name. In its other corner is how much it enlarges, « ×11 »: a sign every language reads, where a
word would be one language's. With `scale: true`, a scale bar is under it too, in its own
kilometres.

The inset enlarges its marks four times or more, each mark there four times that distance from
the nearest, as far as its frame holds them all. It enlarges twice at least: an inset no larger
than the map is not made. It enlarges ×20 at most and never finer than 1:2,000,000: the atlas's
data is Natural Earth's at 1:10,000,000, its coasts and rivers angular and wrong read closer. It
is drawn equirectangular whatever the map's projection, true enough at that size.

Its ground orients a reader at its scale, thin and light, under its places: the borders of its
countries' regions, the atlas's rivers that cross it (the Seine and the Marne at Paris), the
coasts. What else the map draws (its countries, regions, groups, zones, shades, lines, rivers,
reliefs and waters) is drawn in it as on the map, its names written on the map only; the legend
is the map's.

Towns too close to be told apart even so (Valparaíso and Viña del Mar on a map of Chile) are one
agglomeration on the map, never an inset. The most populated one's dot stands for them, their
names after it, « Valparaíso – Viña del Mar » (on two lines where one is too long): each name
written, no dot over another. A zoom asked of them is refused, saying so (lenient: left out).

#refusal(`#map(countries: "Chile", cities: ("Valparaíso", "Viña del Mar"), zoom: "Valparaíso")`, `the places zoom names are too close to be told apart at ×20, the most an inset enlarges a map: leave zoom out to draw them as one agglomeration`)

The main place (its most populated town, else its first peak) keeps its dot and its name on the
map, in the rectangle: Paris never leaves a map of France (unless it would crowd a mark the map
keeps). The other places are drawn in the inset alone, each named there, where they are apart. A
group too wide for its two nearest to be told apart there leaves its farthest marks on the map,
uncrowded once the others are in the inset (Santiago beside Valparaíso and Viña del Mar's inset).
Any other mark within the inset's frame is drawn there too, never twice.

#parameter("zoom") takes:

- `auto` (the default): the map makes the insets it needs, two at most, the most crowded first,
  each of 10 places at most (a map of a hundred cities of the world is not an inset of half of
  them);
- `false`: none; the marks stay where they are, a dot over a ▲ or an icon (the larger marks are
  drawn under the smaller);
- the names of places the map marks (its cities, its points by a place's name or by their
  `name`, its peaks, as they are asked), `zoom: "Paris"` or `zoom: ("Versailles", "Chartres")`: one inset of them and
  the marks crowding them, whatever their distance.

A map with routes, flows or circles, or centered on a pole, has no zoom inset: its places are
where its ways go and its circles overlap by design.

#example(```typ
#map(
  countries: "Italy",
  cities: ("Rome", "Naples", "Pompeii"),
  reliefs: ("Vesuvius", "Etna"),
  width: 7cm,
)
```, beside: false)

#refusal(`#map(countries: "France", cities: ("Paris", "Lyon"), zoom: "Lille")`, `zoom names places the map marks (its cities, points and peaks, as they are asked): "Lille" is none of "Paris" or "Lyon"; or zoom: auto, false`)

== Names and labels <names>

#parameter("labels") says which names are written on the map. Each kind takes `auto` (the map's
choice, the default), `true` or `false`: `labels: (countries: true, reliefs: false)`; or every
kind's at once, `labels: false`.

The countries' names, `countries`:

- With `auto`, the countries asked are named when there are two or more. Each one listed by
  itself is always named, on its land, else beside it with a line; each one of a part of the world
  (`"Europe"`, `"Africa"`) only when its name fits on its land at the map's scale.
- `true` names every country, and the countries of the groups and zones too, as if listed by
  itself. With no country asked, grouped or in a zone (a map framed on a part of the world, a
  past year's map), it names the countries or states within the frame, each where its name fits,
  as a part of the world's.
- `false` names none.

A name fits when, on one line or two, it lies within the country's main part's box and its
corners and the middles of its sides fall on its land as drawn. A country too small for its name
at that scale is left unnamed (on a world map, Niue, the Vatican, Luxembourg: the largest
countries alone are named).

A map of more than 60 places to name (cities, regions, waters, countries) is crowded: there, a
name that would need a line to its place is left out, the others kept readable.

#example(```typ
#map(labels: (countries: true), groups: (
  (legend: "Benelux", countries: (
    "Belgium", "Netherlands", "Luxembourg")),
), width: 5cm)
```)

`labels: false` leaves every name off the map (the dots, lines and the legend stay): a map to fill
in.

#example(```typ
#map(
  countries: ("Spain", "Portugal"),
  cities: ("Madrid", "Lisbon"),
  labels: false,
  width: 5cm,
)
```)

Names are placed apart, never on one another: a relief's, a river's or a sea's that could only
lie over another name is left out (its place still drawn); over a line or a dot it stays. A
city's, a region's and a country's asked are always written. A larger map, or fewer places,
names them all.

A kind's names alone left off: `labels: (reliefs: false)`, the reliefs still tinted (kinds:
`countries`, `cities`, `regions`, `rivers`, `reliefs`, `waters`). One place's: asked as
`(name: "…", label: false)`, drawn without its name, the others named: the city a question asks.

#example(```typ
#map(
  countries: "France",
  cities: ("Paris", (name: "Lyon", label: false), "Marseille"),
  reliefs: ("Alps", "Pyrenees"),
  labels: (reliefs: false),
  width: 5cm,
)
```)

A place can be marked by a number or a letter instead of its name: an exercise's map, "what is
river 2?". `labels: "numbers"` numbers every place asked, `labels: (rivers: "numbers")` a
kind's: each the next number, in the kinds' order (countries, cities, regions, rivers, reliefs,
waters) then the places'. One place's mark is asked as `(name: "Po", label: "B")`, a number or a
letter or two; a number asked is kept and the others skip it.

A mark is in its kind's ink (a river's blue, a relief's brown), so that it is never taken for its
neighbour's. It is never left out: where no room is clear near its place, it goes further, a thin
line leading to it. The answer's map is the same map without them.

#example(```typ
#map(
  countries: "Italy",
  cities: ("Rome", (name: "Milan", label: "A")),
  rivers: (name: "Po", label: "B"),
  reliefs: (name: "Apennines", label: "C"),
  width: 5cm,
)
```)

== Locator, scale, north, parallels and grid <extras>

- #parameter("locator") `true` draws a small map of where the map lies in a corner: the world or
  its part around, the map's frame on it in red (a dot when too small to see), in the corner it
  hides least (the fewest names and dots, then the least of what is asked).
- #parameter("scale") `true` puts a bar in kilometres under the map, a round number, true at the
  map's middle latitude (none on a map of the world: no one scale holds there).
- #parameter("north") `true` puts a north arrow under the map, on its right (refused on a map
  centered on a pole: its north lies toward the pole, a different way at each place).
- #parameter("parallels") `true` draws the equator, the tropics and the polar circles the map
  crosses, dashed, each named in the document's language where its name hides nothing.

#example(```typ
#map(
  countries: "Brazil",
  cities: ("Brasília", "São Paulo", "Manaus"),
  locator: true,
  scale: true,
  north: true,
  parallels: true,
  width: 6cm,
)
```)

#parameter("grid") draws meridians and parallels at a step, each labelled in degrees on the map's
edges, to read a place's latitude and longitude. `true` takes the step of 1, 2, 5, 10, 15, 20 or
30° that puts 10 lines or fewer across the map (France's every 2°, the world's every 30°); a
number is the step in degrees (`grid: 10`). A step drawing more than 100 lines across the map is
refused.

The lines are thin and grey, under the names. The labels stand outside a thin frame, the map
within the rest of `width` and `height`, so that none hides a name nor is cut. Each is written
with its hemisphere's letter in the document's language (5° west `5° O` in French, `5° W` in
English; 5° east `5° O` in German, `5° L` in Portuguese), `0°` without one. When lines are too
close for every label, one in two (or three…) is labelled.

Centered on a pole, its parallels are circles round it, labelled along the meridian where they
hide least, its meridians rays from it, every 30° with `true`. An inset's far land has none.

#example(```typ
#map(
  countries: "France",
  cities: ("Paris", "Brest", "Strasbourg", "Marseille"),
  grid: true,
  width: 6cm,
)
```)

== Size

#parameter("width") and #parameter("height") are the most room the map takes: `8cm` and `7cm` by
default. The map keeps its proportions, so one of them is usually less; the legend and the insets
come under it.

#parameter("detail") is the least distance between two points of an outline on the page: `1pt` by
default. A larger one makes a lighter map, its coasts a little smoother: `2pt` takes a map of
Canada, its thousands of islands and lakes, from some 455 KB to 240 KB in SVG (Notosaurus's
figures take it).
Lakes and lands around smaller than a point across are left out whatever it is: they would not
be seen.

The outlines themselves are chosen by the map's scale, as an atlas's are:

- a world map draws lighter ones (`coarse.cbor`);
- a country's map draws the atlas's own (a hundredth of a degree's grid, about 3 km of detail);
- a map whose scale shows more than these keep, of a frame no larger than 9° (a region, an
  island, a small country: Brittany, Corsica, Greece on a few centimetres), draws each country's
  fine ones (`fine/<code>.cbor`, about 1 km of detail; a far land's, Svalbard's or Alaska's, its
  country's), its regions' too, and the rivers, lakes, seas and reliefs it draws
  (`fine/rivers.cbor`, `fine/lakes.cbor`, `fine/waters.cbor`, `fine/reliefs.cbor`): the Gulf of
  Morbihan, the Peloponnese's fingers, the Loire's meanders as one knows them.

A country's whole (France, the United Kingdom) keeps its own outline on any page, however large.
A map drawn on a projection asked (`projection: "albers"` on a region) has no fine level. The
lakes are Natural Earth's at 1:50m, a little finer only (Lake Geneva some twenty points). A
border two countries share stays one line at every scale. `detail` then thins what is drawn, as
ever.

France at the default `1pt` and at `4pt`: 56 KB and 23 KB in SVG, its coasts as one sees them at
this size.

#example(```typ
#grid(
  columns: 2,
  gutter: 1em,
  map(countries: "France", width: 3.5cm),
  map(
    countries: "France",
    width: 3.5cm,
    detail: 4pt,
  ),
)
```)

== Your own defaults

A Typst function has no `set` rule: give the map your settings once with `map.with`, and use
that map throughout.

#example(```typ
#let my-map = map.with(print: "bw", width: 5cm)
#my-map(groups: (
  (legend: "Benelux", countries: (
    "Belgium", "Netherlands", "Luxembourg")),
))
```)

= Names in six languages <languages>

Every place is found by its code or by its name in English, French, German, Spanish, Italian or
Portuguese. The map writes it in the document's language: #parameter("lang") is `auto` by
default, `text.lang` (set by `#set text(lang: …)`; Typst's default is English). One map, two
documents:

#example(```typ
#let europe = (countries: ("FRA", "DEU"), cities: ("Q90", "Q1726"),
  rivers: "Rhine", width: 4.2cm)
#grid(columns: 2, column-gutter: 6pt,
  { set text(lang: "fr"); map(..europe) },
  { set text(lang: "de"); map(..europe) })
```, beside: false)

The rule is one, for every place (countries, cities, regions, rivers, reliefs, waters, the places
routes and flows pass):

- a code (`"DEU"`, `"FR-BRE"`, `"Q1726"`) is written as the place's name in the document's language;
- a name the place has in another of the six languages is replaced by its name in the document's
  (`"Munich"` in a German document: München);
- a name in the document's language already is kept as written, and so is a name in none of the
  six, such as a former or historical name the atlas knows (Königsberg, Leningrad, Bombay,
  Constantinople) or a variant;
- a city's country after a comma is left off (`"Brest, FR"`: Brest);
- when the atlas lacks the place's name in the document's language, the name is kept as written;
  a name the map chooses itself (a part of the world's countries, a code) is then written in
  English, else in the first of French, German, Spanish, Italian and Portuguese the atlas has,
  else as its source gives it. The atlas has every country's name in all six (CLDR), every
  relief's, nearly every city's, water's and river's; some 230 groups of regions in English only:
  their sources have no more.

#example(```typ
#set text(lang: "de")
#map(cities: ("Munich", "Königsberg", "Q90"), width: 6cm)
```)

`lang: "it"` forces a language whatever the document's; `lang: none` writes every name as given,
codes included. A document in a language outside the six (`"nl"`, `"pl"`) gets its names as
written, as with `none`. The text's language also sets the decimal mark of the values' legend.
Names are compared folded: case, accents, hyphens, apostrophes and dots do not matter
(`"Cote d'Ivoire"` finds `"Côte d'Ivoire"`).

= When a name is refused <refusals>

A name the atlas does not have stops the document, with a message saying what to write instead:
the places it has nearest, or what the name is when the atlas knows it as something else. The
map never draws a place by guess. The messages below are the map's own.

A name the atlas lacks, a letter or two from one it has:

#refusal(`#map(rivers: "Mississipi")`, `no river called "Mississipi" in the atlas; it has "Mississippi": one of them when it is that place written otherwise, else leave it out`)

#refusal(`#map(waters: "Strait of Hormus")`, `no water called "Strait of Hormus" in the atlas; it has "Straße von Hormus": one of them when it is that place written otherwise, else leave it out`)

A name the atlas has as something else:

#refusal(`#map(cities: "Bretagne")`, `no city called "Bretagne" in the atlas: "Bretagne" is a region of France: that country in countries, it in regions`)

#refusal(`#map(countries: "France", regions: "Bavaria")`, `no region called "Bavaria" in the atlas for FRA: "Bavaria" is a region of Allemagne: that country in countries, it in regions`)

#refusal(`#map(regions: "Bretagne")`, `a region ("Bretagne") is shown with its country: put it in countries`)

A name it does not have at all:

#refusal(`#map(countries: "Atlantis")`, `no country called "Atlantis" in the atlas: its usual name, or its three-letter code ("ESP")`)

#refusal(`#map(countries: "France", cities: "Trifouilly")`, `no city called "Trifouilly" in the atlas (Natural Earth's populated places, the places of history lessons): leave it out`)

A past year: notosaurus-atlas has no borders of then (the past's refusals are in
#link(history-manual)[notosaurus-atlas-history's manual]):

#refusal(`#map(year: 1914, countries: "France")`, `a map of 1914 needs the borders of then, which this package lacks: draw it with the map of the package notosaurus-atlas-history (its version this one's), the same map with year`)

A parameter given wrong:

#refusal(`#map(cities: ("Paris", "Lyon"), circles: (values: ("Paris": 12, "Lyon": 2)))`, `circles is (values: ("Tokyo": 37.4, "Delhi": 32.9), unit: "million people"): each city's value, or population("Tokyo", "Delhi"), and its unit as the legend writes it`)

#refusal(`#map(points: ((at: "Rouen", legend: "Port"),))`, `a point's legend says what its icon stands for: (at: …, icon: "harbor", legend: "Port")`)

#refusal(`#map(countries: "Pakistan", circles: (values: population("Hyderabad"), unit: "millions"))`, `several cities called "Hyderabad" in the atlas: population needs the one meant, "Hyderabad, IN" or "Hyderabad, PK" (written so in circles' values, the map draws that one)`)

#refusal(`#map(routes: ((legend: "R", places: ("Madrid", "Lisbon")),))`, `"Madrid" is not by the sea: a sea route passes ports, capes, canals, seas and straits, countries or islands by the sea`)

#refusal(`#map(countries: "France", cities: "Minsk")`, `no city called "Minsk" in the map's countries (FRA) in the atlas; it has one in Biélorussie: "Minsk, BY" if that one is meant, else leave it out`)

#refusal(`#map(countries: "France", points: ((at: "Paris", icon: "spaceport"),))`, `no icon called "spaceport" among the map's 45 (Maki's), named "abbey", "aerodrome", "agriculture", "air base", "airfield", "airport", "antenna"`)

#refusal(`#map(countries: "France", frame: "Atlantis")`, `no place called "Atlantis" to frame the map on (a continent or a part of one, a country, a region of a country shown, a sea): another, or leave the frame out`)

The places a route or a flow passes are all checked before it is drawn: every one the atlas lacks
is said at once.

#parameter("lenient") `true` draws the map anyway: it leaves out what would stop it, and draws the
rest. It does so for:

- a name the atlas lacks (a country, a city, a region, a river, a relief, a water, a place of a
  group, a zone, a route or a flow, a point's, the frame);
- a color not among the ten;
- a key a group, a zone, a route, a flow, a point or a line does not hold;
- an icon word the map's own lack;
- a place `zoom` names that the map does not mark.

A route left with fewer than two places is left out, a flow without one of its ends too; a point
keeps its dot when its icon is left out; a map whose frame is left out is framed as without it.

What was left out is said in the map's metadata, labelled `<notosaurus-atlas-left-out>`: a list
of `(kind: "city", name: "Carnac", said: "no city called …")`, each with the message the map
would have stopped with, empty when nothing was left out. It is read by
`typst query doc.typ "<notosaurus-atlas-left-out>" --field value`.

Anything else given wrong (a wrong type, a route of one place, too many groups) still stops the
map; `false`, the default, stops it on every refusal above.

= Performance <performance>

The atlas is some 7.4 MB of data (13.5 MB unpacked), in CBOR (a binary JSON, which Typst reads), its
outlines stored by delta (a ring's first point, then each point's difference to the one before: a
third lighter, read back by the geometry plugin as it draws them), a border two regions share once. A map
reads only what it needs, and Typst keeps each file it has read for the rest of the document:

- `atlas.cbor` (the countries, cities, lakes and parts of the world, 1 MB) on every map;
- `rivers.cbor`, `reliefs.cbor`, `waters.cbor` (some 0.35 to 0.5 MB each) only when the map asks for
  a river, a relief or a water, frames on a relief or a sea, or has routes or flows;
- `ways.cbor` (the sea ways, 1.6 MB) for routes and flows only;
- `regions/<code>.cbor` (a country's regions, up to 62 kB) only for the countries a region is
  looked for in: each country's regions are a file of their own;
- `coarse.cbor` (lighter outlines) for a frame wider than 120° of longitude, a map centered on a
  pole, and the locator.
- `fine/<code>.cbor` (a country's finer outline and regions, up to 120 kB) only for the countries
  a regional map draws near its frame, its regions only when they are drawn, those it meets.
- `fine/rivers.cbor`, `fine/waters.cbor`, `fine/reliefs.cbor` (0.1 to 0.35 MB) only for a regional
  map that draws a river, a water or a relief; `fine/lakes.cbor` (70 kB) for every regional map
  (its lakes).
- `elevation/coarse.cbor` (65 kB), `elevation/medium.cbor` (0.3 MB) or `elevation/normal.cbor`
  (0.9 MB) only for a map with `elevation: true`, the one of its scale (a world map's, a
  continent's, a country's), only its polygons near the frame unpacked; for a regional map,
  `elevation/fine.cbor` (the list of its tiles, 30 kB) and the tiles its frame meets
  (`elevation/fine/<tile>.cbor`, 5° by 5°, a few kB each, 60 kB at most: the Karakoram's). The
  tints add some half a second to a country's map, one to a continent's or the world's, a tenth
  to a quarter of a second to a regional map's.

On a laptop, each example of the gallery compiles in a quarter to three quarters of a second.
A document of many maps reads each file once.

What grows with a map is its names: each is tried in a few dozen places, against the names,
dots and lines near it (a grid of the page). All of France's 101 départements take under 2
seconds; 135 cities of the United States, 2; 305, some 4.5; a world map of the five parts of the
world with its names, 2 (1.5 without). A school map names a few dozen places at most;
`labels: false` draws the places without their names when the map has many; `labels: (reliefs: false)`
leaves a kind's off.

= Data and licences <licences>

#table(
  columns: (auto, 1fr, auto),
  table.header[Source][What][Licence],
  [#link("https://www.naturalearthdata.com/")[Natural Earth] 5.1.2],
  [countries, cities, regions, rivers, lakes, reliefs, waters, capes; its disputed areas, for the
  lands the UN recognise to another country; the sea ways computed from them], [public domain],
  [#link("https://cldr.unicode.org/")[Unicode CLDR] 46], [the countries' usual names in six languages],
  [Unicode License v3],
  [#link("https://www.wikidata.org/")[Wikidata]],
  [places of history, straits, canals, the peaks and landforms Natural Earth lacks, which peaks
  are volcanoes, the names of regions, nations, rivers and peaks, reservoirs' years], [CC0],
  [#link("https://github.com/mapbox/maki")[Maki] 8.0.1 (Mapbox)], [the map's icons], [CC0 1.0],
  [#link("https://www.ncei.noaa.gov/products/etopo-global-relief-model")[ETOPO 2022] (NOAA NCEI)],
  [the elevation's tints (its 60″ surface grid), #link("https://doi.org/10.25921/fd45-gt74")[doi:10.25921/fd45-gt74]],
  [CC0 1.0],
  [the package's `.typ` files, the build tool], [the code], [MIT],
)

#grid(columns: (1fr, auto), column-gutter: 12pt, align: horizon,
  [#set par(justify: false)
  #natural-earth-credit Natural Earth's data is in the public domain: it asks no credit, and is
  given this one, as its #link("https://www.naturalearthdata.com/about/terms-of-use/")[terms of
  use] suggest.],
  natural-earth-logo(4.5cm))

notosaurus-atlas is under `MIT AND Unicode-3.0 AND CC0-1.0`. Its `NOTICE` says which of its files is under
what, and the licences' texts ship with it. Versions up to 0.19.0 were released under the GNU
Affero General Public License v3.0 or later. notosaurus-atlas-history's sources and licence are
in #link(history-manual)[its manual].

= All the parameters <summary>

#table(
  columns: (auto, 1fr, auto),
  table.header[Parameter][Takes][See],
  [`countries`], [names or ISO codes; a part of the world], [@countries],
  [`cities`], [names, former names, `"Name, Country"`; `(largest: 5, each: true)`], [@cities],
  [`regions`], [regions of the countries shown], [@regions],
  [`rivers`, `reliefs`, `waters`], [names], [@natural],
  [`groups`], [`(legend, countries, regions, color)`], [@groups],
  [`zones`], [`(legend, countries, regions, places, around, shape, color)`; `(shape, key)`], [@zones],
  [`print`], [`"color"`, `"bw"`], [@groups],
  [`elevation`], [`false`, `true`: the land in tints of its altitude], [@elevation],
  [`circles`], [`(values: (city: number), unit)`, yours or `population(…)`'s], [@circles],
  [`shades`], [`(values: (place: number), unit, classes or breaks, center)`; a shape's features: `shape`, `key`, `values` or `value`], [@shades],
  [`routes`], [`(legend, places, by: "sea" or "land", color)`], [@routes],
  [`flows`], [`(from, to, legend, value, label, color)`; an end `(places, name)`], [@flows],
  [`points`], [`(at: a place or (lat, lon), name, icon, legend)`; `(shape, key, icon, legend)`], [@points],
  [`lines`], [`(name, through, between or shape, style, color)`], [@lines],
  [`icon-set`], [`auto` (the map's own icons), `none` or a function], [@icons],
  [`frame`], [a continent, a part of the world, a country, a region, a sea], [@frame],
  [`pole`], [`none`, `"north"`, `"south"`], [@pole],
  [`projection`], [`auto`, `"equirectangular"`, `"albers"`, `"lambert"`, `"equal-earth"`], [@projection],
  [`insets`], [`true`, `false`], [@insets],
  [`zoom`], [`auto`, `false`, places' names: `"Paris"`, `("Paris", "La Défense")`], [@zoom],
  [`labels`], [`auto`, `true`, `false`, `"numbers"`, or each kind's: `(countries: true, rivers: "numbers")`; a place's `(name, label: false or 2)`], [@names],
  [`locator`, `scale`, `north`, `parallels`], [`false`, `true`], [@extras],
  [`grid`], [`false`, `true`, a step in degrees: `10`], [@extras],
  [`width`, `height`], [lengths: `8cm`, `7cm`], [Size],
  [`detail`], [a length on the page: `1pt`, `2pt` lighter], [Size],
  [`lenient`], [`false`, `true`: what the atlas lacks left out, listed], [@refusals],
  [`year`], [from 1992, today's world; before, notosaurus-atlas-history's], [#link(history-manual)[history]],
  [`lang`], [`auto` (the document's), a language's code, `none` (as written)], [@languages],
)

`borders` is how notosaurus-atlas-history gives its borders to this map; a document never sets
it.

= The map's icons <all-icons>

The 45 icons of `icon-set: auto`, from Maki #map-icons.maki (Mapbox, CC0 1.0), each with the words
that name it. Any case works, and hyphens count as spaces.

#{
  let by-icon = (:)
  for (word, name) in map-icons.words {
    by-icon.insert(name, by-icon.at(name, default: ()) + (word,))
  }
  set par(justify: false)
  grid(columns: 3, column-gutter: 10pt, row-gutter: 8pt,
    ..map-icons.icons.keys().map(name => grid(columns: (auto, 1fr), column-gutter: 6pt, align: horizon,
      atlas-icon(name, size: 16pt), text(8.5pt, by-icon.at(name).map(w => raw(w)).join(", ")))))
}
