// The manual of notosaurus-atlas and notosaurus-atlas-history: every map in it drawn as it is
// read, by the code beside it (tools/docs.py manual; tests/test_docs.py checks each refusal it
// quotes against Typst's own message)
#import "@preview/notosaurus-atlas:0.23.0": map, population, atlas-icon, map-icons
#import "@preview/notosaurus-atlas-history:0.23.0" as history

#let version = "0.23.0"
#let accent = rgb("#0b6aa8")

#set document(title: "notosaurus-atlas: the manual", author: "Chabanois Cédric")
#set page(
  paper: "a4",
  margin: (x: 2cm, top: 2cm, bottom: 2.2cm),
  numbering: "1",
  footer: context if counter(page).get().first() > 1 {
    set text(8.5pt, fill: luma(110))
    [notosaurus-atlas #version — the manual #h(1fr) #counter(page).display()]
  },
)
#set text(font: "Libertinus Serif", size: 10.5pt, lang: "en")
#set par(justify: true, leading: 0.62em)
#set heading(numbering: "1.1")
#show heading: set text(font: "DejaVu Sans", weight: "bold")
#show heading.where(level: 1): it => {
  pagebreak(weak: true)
  set text(17pt, fill: accent)
  block(below: 1em, it)
}
#show heading.where(level: 2): set text(12pt)
#show heading.where(level: 3): set text(10.5pt)
#show raw: set text(font: "DejaVu Sans Mono", size: 8.5pt)
#show raw.where(block: true): it => block(
  fill: luma(246), stroke: 0.5pt + luma(220), radius: 3pt, inset: 7pt, width: 100%, it,
)
#show link: it => text(fill: accent, it)
#set table(stroke: 0.5pt + luma(200), inset: 5pt)
#show table.cell.where(y: 0): set text(weight: "bold")

// An example: its code, and the map it draws (the same text, evaluated). `past`: drawn with
// notosaurus-atlas-history's map; `beside`: the map to the right of the code, else under it
#let example(code, past: false, beside: true) = {
  set par(justify: false)
  let drawn = eval(code.text, mode: "markup", scope: (map: if past { history.map } else { map }, population: population))
  let source = raw(code.text, lang: "typ", block: true)
  block(breakable: false, above: 1.1em, below: 1.3em, if beside {
    grid(columns: (1fr, auto), column-gutter: 10pt, align: top, source, drawn)
  } else {
    stack(spacing: 8pt, source, align(center, drawn))
  })
}

// A refusal: the code, and the message Typst stops with (the test checks it is the map's own)
#let refusal(code, message, past: false) = block(breakable: false, above: 0.9em, below: 0.9em, {
  set par(justify: false)
  raw(code.text, lang: "typ", block: true)
  block(inset: (left: 10pt), stroke: (left: 2pt + rgb("#b52020")), text(9pt, message.text))
})

#let parameter(name) = raw(name)

// ─── Title ───────────────────────────────────────────────────────────────────────────────────
#page(numbering: none, {
  v(2.5cm)
  text(font: "DejaVu Sans", 30pt, weight: "bold", fill: accent)[notosaurus-atlas]
  v(4pt)
  text(14pt)[School maps for Typst, drawn from names only]
  v(6pt)
  text(11pt, fill: luma(90))[The manual of notosaurus-atlas and notosaurus-atlas-history, version #version]
  v(1.2cm)
  set par(justify: false)
  align(center, grid(columns: 2, column-gutter: 14pt, align: horizon,
    map(countries: "France", cities: ("Paris", "Lyon", "Marseille", "Bordeaux"), rivers: ("Seine", "Loire", "Rhône"),
      width: 7cm, height: 7cm),
    history.map(year: 1914, width: 7cm, height: 7cm, groups: (
      (legend: "Triple Entente", countries: ("France", "United Kingdom", "Russia")),
      (legend: "Triple Alliance", countries: ("Germany", "Austria-Hungary", "Italy")),
    )),
  ))
  v(1fr)
  set text(9.5pt, fill: luma(70))
  [Every map in this manual is drawn by the code printed beside it, when the manual is compiled.\
  Source, releases and gallery: #link("https://github.com/cchabanois/notosaurus-atlas") ·
  #link("https://cchabanois.github.io/notosaurus-atlas/")]
})

#outline(depth: 2, indent: 1.2em)

= Introduction

notosaurus-atlas is a ready-made school atlas for Typst. Its one function, `map`, draws a
geographic map from names only. You never give it an outline, a coordinate or a position: the
atlas has the places, and the map frames them, colours them, places their names so that they
do not overlap, and draws its legend.

#example(```typ
#map(
  countries: ("Spain", "Portugal"),
  cities: ("Madrid", "Lisbon", "Barcelona", "Seville"),
  rivers: ("Tagus", "Ebro"),
)
```)

It comes as two packages, built together at one version:

- *notosaurus-atlas* draws today's world. Its licence is `MIT AND Unicode-3.0`.
- *notosaurus-atlas-history* draws the same map with the borders of a past year, from 1815 to
  1991 (@past). Its `map` is notosaurus-atlas's, given those borders; it imports notosaurus-atlas
  at the same version. Its licence is `MIT AND CC0-1.0` (@licences).

The atlas was made for #link("https://github.com/cchabanois/notosaurus")[Notosaurus], which turns
a lesson into flashcards: its AI writes a figure's names, and this atlas draws the map. That is
why the map never guesses: a name it does not know stops the document with a message saying
what it has nearest (@refusals), so that the next try is right.

== Installing

The packages are not on Typst Universe. Download both archives of a
#link("https://github.com/cchabanois/notosaurus-atlas/releases")[release] and unpack each as a
local package, in `{data-dir}/typst/packages/preview/<name>/<version>/`. On Linux `{data-dir}`
is `~/.local/share`; #link("https://github.com/typst/packages#local-packages")[Typst's packages]
give it for other systems.

```sh
dir=~/.local/share/typst/packages/preview
mkdir -p $dir/notosaurus-atlas/0.23.0 $dir/notosaurus-atlas-history/0.23.0
tar -xzf notosaurus-atlas-0.23.0.tar.gz -C $dir/notosaurus-atlas/0.23.0
tar -xzf notosaurus-atlas-history-0.23.0.tar.gz -C $dir/notosaurus-atlas-history/0.23.0
```

Then import one of them, not both:

- For maps of today's world only, import *notosaurus-atlas*.
- For maps of past years, import *notosaurus-atlas-history*. Its `map` replaces the atlas's and
  draws today's world too (without `year`, or with a year from 1992 on): a document needs no other
  import. Its borders are CC0 and public domain, its code MIT (@licences).

```typ
#import "@preview/notosaurus-atlas:0.23.0": map           // today's world
#import "@preview/notosaurus-atlas-history:0.23.0": map   // today's world and past years
```

Both packages also export `population` (@circles).

A map is a block, like an image: put it in a figure, a grid, a page of its own. The examples of
this manual are compiled on a page as large as the map
(`#set page(width: auto, height: auto, margin: 6pt)`); the map's text takes the document's font.

== How a map is made

+ Each place is found in the atlas by its code (the safest, @codes) or by its name in any of six
  languages. Its label is written in the document's language (@languages).
+ The map is framed on what it is about: the countries, regions, groups, zones, cities, routes,
  flows, points and lines asked; else on the rivers and reliefs; else on the waters. A tenth is
  added around, and the frame is never a thin strip, so that the neighbours show.
+ What is around is drawn grey, cut to the frame. Countries asked are white with a dark outline;
  the sea is pale blue.
+ Names are placed where they do not overlap one another, and never cut by the frame. The legend
  under the map says what the groups, zones, routes, kinds of flows, lines, icons and circles are.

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
three-letter ISO code: `"Germany"`, `"Allemagne"`, `"Deutschland"` and `"DEU"` are one country.
A single name can be given without a list. The countries are drawn white and the map is framed on
them. When two or more are asked, each is named on its land, or beside it with a line when it is
too small.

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
The atlas has some 3,560 cities, from Natural Earth's populated places: every country's capital
and its other capitals (The Hague, Kyoto); every first-level division's capital (a French
région's, a US state's, a province's: Rennes, Sacramento); each country's 15 most populated
cities and every city of half a million people or more (Bonn). It also has some 130 places of
history lessons that Natural Earth lacks or names otherwise, from Wikidata: Troy, Carthage, Aix-la-Chapelle, Verdun, Austerlitz, Wittenberg,
Ðiện Biên Phủ… A city is found by its name in any of the six languages (`"Seville"`, `"Séville"`,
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

== Regions <regions>

#parameter("regions") colours regions of the countries shown. A region is one of a country's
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
gulfs, bays, straits, canals and lakes. A relief or a water too small to see is ringed instead.
When a name is shared, the one on the countries shown is taken, the largest first. A water in
several parts (an ocean's north and south) is drawn whole. Each takes one name alone as
`countries` does: `rivers: "Loire"`. Natural Earth's world rivers, Europe's smaller ones, North America's of 200 km or
more and Australia's; a river that runs only in the rains (Australia's Cooper Creek) is dashed. A river is found by its names in the six languages (Wikidata's for the
rivers Natural Earth names in English alone: "Irtych", "Douro", "Dniestr") and written in the
page's. Every map draws the lakes and reservoirs (Natural Earth's 1:50m lakes, and its
1:10m ones of 100 km² or more: the Volga's, the Tagus's); a river runs into them and out of
them, its line never broken where it crosses one the map doesn't draw. A lake a river drawn
crosses is drawn as its water, outlined in its blue: a thin reservoir reads as the river's course. A map of a past
year draws a reservoir only from the year it was filled (Natural Earth's, else Wikidata's: the
Volga's, the Dnieper's, Lake Nasser), the river's course before; a lake a dam only raised, or a
reservoir of no known year, is drawn on every map.

#example(```typ
#map(
  countries: "Italy",
  reliefs: ("Alps", "Apennines"),
  waters: ("Adriatic Sea", "Tyrrhenian Sea"),
  rivers: "Po",
  width: 6.5cm,
)
```)

Without countries, regions, cities or anything else to frame, the map is framed on its rivers
and reliefs; with waters alone, on the smallest of them. A river, relief or water whose place is
out of the frame pulls the frame to it, so that its name has room.

#example(```typ
#map(rivers: "Nile", reliefs: "Sahara", width: 6cm)
```)

The atlas has some 1,400 rivers (Natural Earth's, with Europe's smaller ones), 1,000 reliefs and
650 waters, the sea's main straits, channels and canals among them (from Wikidata: the Strait of
Hormuz, the Bosporus, the English Channel, the Suez and Panama canals…).

= Colours and legends

== Groups <groups>

#parameter("groups") colours countries or regions by group, one colour each, and names each group
in the legend. A group is a dictionary: its `legend`, what the legend says of it, and its
`countries`, its `regions`, or both (a list, or one name alone: `countries: "Spain"`). Countries in a group need not be in `countries`: the map is framed on all the
groups. A country belongs to one group at most.

#example(```typ
#map(groups: (
  (legend: "Benelux", countries: (
    "Belgium", "Netherlands", "Luxembourg")),
  (legend: "Nordic Council", countries: ("Denmark",
    "Norway", "Sweden", "Finland", "Iceland")),
), width: 6.5cm)
```)

The colours are Okabe and Ito's, told apart by readers who see colours differently. There are
eight: a map takes at most eight groups and zones together. A region in a group is one of a
country shown or grouped:

#example(```typ
#map(countries: "Germany", groups: (
  (legend: "Former East Germany", regions: (
    "Brandenburg", "Mecklenburg-Western Pomerania",
    "Saxony", "Saxony-Anhalt", "Thuringia", "Berlin")),
), width: 5.5cm)
```)

On a map of a past year, a group can also take an `empire`: a state and every land it ruled that
year (@past).

For a page printed in black and white, #parameter("print") `"bw"` (`"colour"` by default) gives each group and zone a black
pattern in place of its colour (lines at their own angle, a grid, crosses, dots), the legend's
samples too: in grey, two colours can read the same; two patterns never do.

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
name, as a dictionary for `circles`' `values`: `population("Tokyo", "Delhi")`. They are each city's urban
area in millions, rounded to a tenth, from Natural Earth's populated places (5.1.2, `POP_MAX`),
and they date from *circa 2010*. For the 500 or so largest urban areas they are the UN's
_World Urbanization Prospects_ (2007 revision) estimates, taken by Natural Earth in 2010; for
the others they are derived from LandScan. A name cities of several countries share (Hyderabad, Valencia, London) is refused by
`population()`, which knows no map's countries: write the one meant with its country,
`population("Hyderabad, PK")`, and the map draws that very city. Write a newer source's numbers when the map needs
today's. In every language that writes a decimal comma (`#set text(lang: …)`: French, German, Spanish,
Italian, Portuguese, Dutch, Polish, Russian, the Nordic languages and some forty more), the
legend writes one; a point otherwise. The language decides, not the region: Mexico's Spanish
gets a comma too. A value under another name of a city in `cities` ("Séville" for "Seville")
is that city's: one dot, one circle.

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

= Routes and flows

== Routes <routes>

#parameter("routes") draws journeys: a line with arrows from place to place, each route in its
colour and named in the legend. A route is `(legend: …, places: (…), by: "sea")`; `by` is
`"sea"` (the default) or `"land"`. Its places, two at least, in their order, can be cities,
capes, canals, seas and straits, countries, islands or parts of the world.

By sea, the map works out the way over the water from each place to the next: the shortest one
along the atlas's sea ways (nodes off the coasts and over the open sea, each joined to those it
sees). It never crosses land, and keeps out of the polar ice unless a place of the route is
there. A sea route goes round Africa unless the Suez Canal is one of its places; likewise for
the Panama Canal.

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
Routes and kinds of flows together take at most eight colours.

== Flows <flows>

#parameter("flows") draws curved arrows from a place to another, as wide as their value. A flow is
a dictionary: `from` and `to` (a place each), `legend` (what the legend says of its legend: one
colour for each), `value` (a number: the arrow's width, relative to the others), `label`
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
dot and a `legend` saying what the icon stands for (@icons).

#example(```typ
#map(countries: "France", points: (
  (name: "Lascaux", at: (45.05, 1.17)),
  (name: "Chauvet", at: (44.39, 4.42)),
), width: 5.5cm)
```)

== Lines <lines>

#parameter("lines") draws a line through points: a wall, a road, a railway, a front, a border of
your own. A line is `(name: …, through: ((lat, lon), …), style: …)`, two points at least, in their
order. Its style is `"wall"`, `"road"`, `"rail"`, `"front"`, `"border"` or `"line"` (the default);
a named line is in the legend.

#example(```typ
#map(
  year: 1916,
  countries: ("France", "Belgium"),
  cities: ("Paris", "Verdun"),
  lines: ((
    name: "Western Front (approximate)",
    style: "front",
    through: ((51.13, 2.75), (50.85, 2.88),
      (50.29, 2.78), (49.58, 3.0), (49.25, 4.03),
      (49.16, 5.38), (48.9, 5.54), (48.9, 6.05),
      (47.5, 7.15)),
  ),),
  width: 6cm,
)
```, past: true)

== Icons <icons>

A point's `icon` is drawn in place of its dot: `(at: …, icon: …, legend: …)`, where `icon` is an
English word (`"harbor"`, `"factory"`), `at` a city of the atlas or `(latitude, longitude)`, and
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

== Polar views <pole>

#parameter("pole") centres the map on a pole: `"north"` or `"south"`. The map is then an azimuthal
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
cities in it. A city asked in a far part of a country shown (Cayenne with France) brings that
part's inset too. #parameter("insets") is `true` (the default); `insets: false` draws them where they
lie, on one map. A map with routes, flows, groups, zones, circles, points, lines, a frame, a year
or a pole is always one map.

#example(```typ
#map(
  countries: ("France", "Guadeloupe", "Martinique", "La Réunion"),
  cities: "Paris",
  width: 7cm,
)
```, beside: false)

== Names and labels <names>

#parameter("labels") says which names are written on the map, each kind's `auto` (the map's
choice, the default), `true` or `false`: `labels: (countries: true, reliefs: false)`; or every
kind's at once, `labels: false`. The countries' names, `countries`: with `auto`, the
countries asked are named when there are two or more: each one listed by itself always, on its
land, else beside it with a line; each one of a part of the world (`"Europe"`, `"Africa"`) only
when its name fits on its land at the map's scale. A name fits when, on one line or two, it lies
within the country's main part's box and its corners and the middles of its sides fall on its
land as drawn; a country too small for its name at that scale is left unnamed (on a world map,
Niue, the Vatican, Luxembourg: the largest countries alone are named). `true` names every
country, and the countries of the groups and zones too, as if listed by itself; with no country
asked, grouped or in a zone (a map framed on a part of the world, a past year's map), it names the countries or states
within the frame, each where its name fits, as a part of the world's; `false` names none.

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

== Locator, scale and parallels <extras>

#parameter("locator") `true` draws a small map of where the map lies in a corner: the world or its
part around, the map's frame on it in red (a dot when too small to see), in the corner it hides
least (the fewest names and dots, then the least of what is asked). #parameter("scale") `true`
puts a bar in kilometres under the map, a round number, true at the map's middle latitude (none
on a map of the world: no one scale holds there). #parameter("parallels") `true` draws the
equator, the tropics and the polar circles the map crosses, dashed, each named in the document's
language where its name hides nothing.

#example(```typ
#map(
  countries: "Brazil",
  cities: ("Brasília", "São Paulo", "Manaus"),
  locator: true,
  scale: true,
  parallels: true,
  width: 6cm,
)
```)

== Size

#parameter("width") and #parameter("height") are the most room the map takes: `8cm` and `7cm` by
default. The map keeps its proportions, so one of them is usually less; the legend and the insets
come under it.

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

= Past years <past>

#block(fill: rgb("#eef5fb"), stroke: 0.6pt + accent, radius: 3pt, inset: 9pt, width: 100%, {
  set par(justify: false)
  [*Import notosaurus-atlas-history* for maps of past years:
  `#import "@preview/notosaurus-atlas-history:0.23.0": map`. Its `map` replaces notosaurus-atlas's
  (import one or the other, not both): it takes `year`, and draws today's world as well.]
})

notosaurus-atlas-history's `map` is notosaurus-atlas's, with #parameter("year") drawing the states
of that year: their borders, their names, the colonies with their empire. Everything else is the
same. A year is a whole number (`year: 1914`); `"1914"` is refused, said. Under the year's
states, today's land is drawn grey: a land the sources leave to no state (the Gold Coast's
inland in 1900) reads as land, never as the sea.

#example(```typ
#map(
  year: 1938,
  countries: "Czechoslovakia",
  cities: "Prague",
  width: 6cm,
)
```, past: true)

== The years

`year` is any year from 1815 to 1991. The atlas has twenty layers of borders, nine of them for
decolonisation, each taken on one day of its year (the 1st of July; the 1st of January for 1866,
1963 and 1969) and standing for the years around it, a few at most since 1945.
A year from 1992 on draws today's countries, as notosaurus-atlas does.

#table(
  columns: (auto, auto, 1fr),
  table.header[Layer][Stands for][What it shows],
  [1815], [1815–1858], [the Congress of Vienna's Europe],
  [1866], [1859–1870], [Italy made, Germany not yet],
  [1880], [1871–1884], [after Germany's unity, before Africa's partition],
  [1900], [1885–1913], [Africa partitioned],
  [1914], [1914–1918], [the First World War's Europe],
  [1925], [1919–1937], [between the wars],
  [1938], [1938], [after the Anschluss, before Munich],
  [1942], [1939–1944], [Europe under Germany, Asia under Japan],
  [1946], [1945–1946], [Germany's four zones],
  [1948], [1947–1948], [India and Pakistan, Burma, Ceylon, Israel],
  [1950], [1949–1952], [the two Germanies, the People's Republic of China, Indonesia],
  [1955], [1953–1955], [Indochina's states, the two Vietnams],
  [1957], [1956–1958], [Sudan, Morocco, Tunisia, Ghana],
  [1960], [1959–1960], [the Cold War, before Africa's independences of that summer],
  [1963], [1961–1963], [Africa's independences, Algeria],
  [1965], [1964–1966], [Kenya, Zambia, Malawi, the Gambia],
  [1969], [1967–1970], [Botswana, Lesotho, Mauritius, Swaziland, Equatorial Guinea],
  [1972], [1971–1973], [Bangladesh, the Gulf's emirates],
  [1976], [1974–1978], [the Portuguese Empire's end],
  [1985], [1979–1991], [the Cold War's last years],
)

== States and empires

A state is named as it was then, in any of the six languages: `"Austria-Hungary"`,
`"Autriche-Hongrie"`, `"Soviet Union"`, `"West Germany"`, `"American occupation zone in Germany"`.
The usual name of today's country on its land also finds it when the state was that country then
(`"Russia"` for the Russian Empire, `"France"` for the Third Republic). When it was another
state's land, the map says which states were there (@refusals).

A group's #parameter("empire") holds a state and every land it ruled that year, its colonies and
protectorates, in its colour:

#example(```typ
#map(year: 1900, frame: "Africa", groups: (
  (legend: "British Empire", empire: "United Kingdom"),
  (legend: "French Empire", empire: "France"),
), width: 6.5cm)
```, past: true)

A map of a past year takes no `regions` (the atlas's regions are today's), and no zones of
regions. Its cities, rivers, reliefs, waters, routes and flows are the present's.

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
routes and flows pass, the past's states):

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
  relief's, nearly every city's and water's; rivers' names outside Europe and some 230 groups of
  regions in English only, and some past states in only some of the six: their sources have no
  more.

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

#refusal(`#map(countries: "France", cities: "Carnac")`, `no city called "Carnac" in the atlas (a country's capital, its regions' capitals, its largest cities, the places of history lessons): leave it out`)

A past year, with notosaurus-atlas or out of the layers' years:

#refusal(`#map(year: 1914, countries: "France")`, `a map of 1914 needs the borders of then, which this package lacks: draw it with the map of the package notosaurus-atlas-history (its version this one's), the same map with year`)

#refusal(`#map(year: 1700, countries: "France")`, `no borders of 1700 in the atlas: it has those of 1815–1858, 1859–1870, 1871–1884, 1885–1913, 1914–1918, 1919–1937, 1938–1938, 1939–1944, 1945–1946, 1947–1948, 1949–1952, 1953–1955, 1956–1958, 1959–1960, 1961–1963, 1964–1966, 1967–1970, 1971–1973, 1974–1978, 1979–1991 and today's (from 1992); no year for another time`, past: true)

A state of the past without its year, and today's country in a year it was not a state:

#refusal(`#map(countries: "Austria-Hungary")`, `no country called "Austria-Hungary" in the atlas: "Austria-Hungary" is a state of the past in the atlas: year: a year of its time (the atlas has it in 1880, 1900, 1914); before 1815, today's countries on its land`, past: true)

#refusal(`#map(year: 1914, countries: "Poland")`, `no state called "Poland" in 1914 in the atlas: its land was then "Empire allemand", "Empire russe", "Autriche-Hongrie"; those, as they were named`, past: true)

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

= Performance <performance>

The atlas is some 2.3 MB of data in notosaurus-atlas (7 MB unpacked) and 1.6 MB in
notosaurus-atlas-history (4.7 MB), its outlines stored by delta (a ring's first point, then each
point's difference to the one before: a third lighter, read back as its file is read). A map
reads only what it needs, and Typst keeps each file it has read for the rest of the document:

- `atlas.json` (the countries, cities, lakes and parts of the world, 1.1 MB) on every map;
- `rivers.json`, `reliefs.json`, `waters.json` (some 0.4 to 0.6 MB each) only when the map asks for
  a river, a relief or a water, or frames on a relief or a sea;
- `ways.json` (the sea ways, 1 MB) for routes and flows, and for placing the names of several
  countries;
- `regions/<code>.json` (a country's regions, up to 100 kB) only for the countries a region is
  looked for in: each country's regions are a file of their own;
- `coarse.json` (lighter outlines) for a frame wider than 120° of longitude;
- with notosaurus-atlas-history, `borders/<year>.json` (some 0.35 MB a layer) for the year's layer
  only.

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
  [countries, cities, regions, rivers, reliefs, waters, capes; the sea ways computed from them], [public domain],
  [#link("https://cldr.unicode.org/")[Unicode CLDR] 46], [the countries' usual names in six languages],
  [Unicode License v3],
  [#link("https://www.wikidata.org/")[Wikidata]],
  [places of history, straits, canals, the names of regions, nations and past states], [CC0],
  [#link("https://www.openhistoricalmap.org/")[OpenHistoricalMap]], [past borders (history)], [CC0],
  [#link("https://www.naturalearthdata.com/")[Natural Earth]],
  [the states OpenHistoricalMap lacks (history), made of today's countries and divisions],
  [public domain],
  [the packages' `lib.typ` and `internal.typ`, the build tool], [the code], [MIT],
)

notosaurus-atlas is under `MIT AND Unicode-3.0`. notosaurus-atlas-history is under
`MIT AND CC0-1.0`: the states OpenHistoricalMap lacks are made of Natural Earth's countries and
divisions. Each package's `NOTICE` says which of its files is under what, and the licences' texts
ship with them. Versions up to 0.19.0 were released under the GNU Affero General Public License
v3.0 or later; notosaurus-atlas-history up to 0.23.0 under `MIT AND GPL-3.0-only`, its borders
derived in part from André Ourednik's historical-basemaps (GPL-3.0).

= All the parameters <summary>

#table(
  columns: (auto, 1fr, auto),
  table.header[Parameter][Takes][See],
  [`countries`], [names or ISO codes; a part of the world], [@countries],
  [`cities`], [names, former names, `"Name, Country"`], [@cities],
  [`regions`], [regions of the countries shown], [@regions],
  [`rivers`, `reliefs`, `waters`], [names], [@natural],
  [`groups`], [`(legend, countries, regions)`; `empire` with a year], [@groups],
  [`zones`], [`(legend, countries, regions, places, around)`], [@zones],
  [`print`], [`"colour"`, `"bw"`], [@groups],
  [`circles`], [`(values: (city: number), unit)`, yours or `population(…)`'s], [@circles],
  [`routes`], [`(legend, places, by: "sea" or "land")`], [@routes],
  [`flows`], [`(from, to, legend, value, label)`; an end `(places, name)`], [@flows],
  [`points`], [`(at: a place or (lat, lon), name, icon, legend)`], [@points],
  [`lines`], [`(name, through, style)`], [@lines],
  [`icon-set`], [`auto` (the map's own icons), `none` or a function], [@icons],
  [`frame`], [a continent, a part of the world, a country, a region, a sea], [@frame],
  [`pole`], [`none`, `"north"`, `"south"`], [@pole],
  [`insets`], [`true`, `false`], [@insets],
  [`labels`], [`auto`, `true`, `false`, or each kind's: `(countries: true, reliefs: false)`], [@names],
  [`locator`, `scale`, `parallels`], [`false`, `true`], [@extras],
  [`width`, `height`], [lengths: `8cm`, `7cm`], [Size],
  [`year`], [1815 to 1991 (history); from 1992, today], [@past],
  [`lang`], [`auto` (the document's), a language's code, `none` (as written)], [@languages],
)

`borders` is how notosaurus-atlas-history gives its borders to notosaurus-atlas's map; a document
never sets it.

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
