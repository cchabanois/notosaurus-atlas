// The manual of notosaurus-atlas-history: the past's maps, every one drawn as it is read, by
// the code beside it (tools/docs.py manual; tests/test_docs.py checks each refusal it quotes
// against Typst's own message). Everything else the map does is notosaurus-atlas's manual's,
// docs/manual.typ; their style docs/manual-style.typ
#import "@preview/notosaurus-atlas-history:0.32.0": map, population
#import "manual-style.typ": manual, refusal, parameter, natural-earth-credit, natural-earth-logo
#import "manual-style.typ" as style
#let version = "0.32.0"
#let atlas-manual = "https://cchabanois.github.io/notosaurus-atlas/manual.pdf"
#let example = style.example.with(scope: (map: map, population: population))

#show: manual.with(
  package: "notosaurus-atlas-history",
  tagline: [School maps of a past year for Typst, from 1810 to 1991],
  version: version,
  cover: grid(columns: 2, column-gutter: 14pt, align: horizon,
    map(year: 1914, width: 7cm, height: 7cm, groups: (
      (legend: "Triple Entente", countries: ("France", "United Kingdom", "Russia")),
      (legend: "Triple Alliance", countries: ("Germany", "Austria-Hungary", "Italy")),
    )),
    map(year: 1900, frame: "Africa", width: 7cm, height: 7cm, groups: (
      (legend: "British Empire", empire: "United Kingdom"),
      (legend: "French Empire", empire: "France"),
    )),
  ),
)

= Introduction

notosaurus-atlas-history draws the maps of
#link("https://github.com/cchabanois/notosaurus-atlas/tree/main/packages/notosaurus-atlas")[notosaurus-atlas]
with the borders of a past year, from 1810 to 1991. Its `map` is notosaurus-atlas's, the same in
every way, given those borders and a #parameter("year"). This manual teaches what the past adds:
the years, the states and empires, the past's refusals, its data and licences. Everything else
(cities, rivers, groups, zones, routes, flows, points, lines, frames, names and languages) is
taught by #link(atlas-manual)[notosaurus-atlas's manual], and works the same on a past year's map.

== Installing

notosaurus-atlas-history is not on Typst Universe yet; notosaurus-atlas, which it imports at its
own version, is, and Typst downloads it. Download notosaurus-atlas-history's archive from a
#link("https://github.com/cchabanois/notosaurus-atlas/releases")[release] and unpack it as a
local package; to use them offline, unpack notosaurus-atlas's archive beside it. Each goes in
`{data-dir}/typst/packages/preview/<name>/<version>/`. On Linux `{data-dir}` is `~/.local/share`; #link("https://github.com/typst/packages#local-packages")[Typst's packages]
give it for other systems.

```sh
dir=~/.local/share/typst/packages/preview
mkdir -p $dir/notosaurus-atlas-history/0.32.0
tar -xzf notosaurus-atlas-history-0.32.0.tar.gz -C $dir/notosaurus-atlas-history/0.32.0
```

Then import notosaurus-atlas-history alone: its `map` replaces notosaurus-atlas's and draws
today's world too (without `year`, or with a year from 1992 on). It also exports `population`,
`atlas-icon` and `map-icons`.

```typ
#import "@preview/notosaurus-atlas-history:0.32.0": map
```

= A past year's map <past>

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
```)

= The years <years>

`year` is any year from 1810 to 1991. The atlas has twenty-five layers of borders, nine of them for
decolonisation, each taken on one day of its year (the 1st of July; the 1st of June for 1812,
before Napoleon's campaign in Russia; the 10th of November for 1840; the 1st of January for 1866,
1963 and 1969; the 31st of August for 1939, the eve of the war; the 1st of December for 1990,
Germany one again) and standing for the years around it, a few at most from 1945 to 1978 (1985's:
1979–1989). A year from 1992 on draws today's countries, as notosaurus-atlas does: the lands as
the United Nations recognise them.

#table(
  columns: (auto, auto, 1fr),
  table.header[Layer][Stands for][What it shows],
  [1812], [1810–1813], [Napoleon's Empire at its largest],
  [1815], [1814–1829], [the Congress of Vienna's Europe],
  [1840], [1830–1847], [Belgium, Greece and Latin America's states; California Mexico's, Texas a republic],
  [1850], [1848–1858], [California the United States', before Italy's unity],
  [1866], [1859–1870], [Italy made, Germany not yet],
  [1880], [1871–1884], [after Germany's unity, before Africa's partition],
  [1900], [1885–1913], [Africa partitioned],
  [1914], [1914–1918], [the First World War's Europe],
  [1925], [1919–1937], [between the wars],
  [1938], [1938], [after the Anschluss, before Munich],
  [1939], [1939], [Europe on the eve of the war],
  [1942], [1940–1944], [Europe under Germany, Asia under Japan],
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
  [1985], [1979–1989], [the Cold War's last years],
  [1990], [1990–1991], [Germany one again, before the Soviet Union's end],
)

= States and empires <states>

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
```)

A map of a past year takes no `regions` (the atlas's regions are today's), and no zones of
regions. Its cities, rivers, reliefs, waters, routes and flows are the present's.

== Divided Berlin <berlin>

From 1949 to 1989, a map can show the two halves of Berlin by their names, `"West Berlin"` and
`"East Berlin"`, as it shows a state. They are drawn only when asked, and a map of them alone is
framed on the city. A line `between` West Berlin and East Germany goes all round West Berlin, as
the Wall did; between the two Berlins, it is the part that cut the city in two. The Wall was
built in August 1961: before, the same line is a border, and its name is yours to give.

#example(```typ
#map(
  year: 1985,
  countries: ("West Berlin", "East Berlin"),
  lines: (
    name: "Berlin Wall",
    style: "wall",
    between: ("West Berlin", "East Germany"),
  ),
  width: 5cm,
)
```)

East Berlin's outer edge is approximate: it is today's Berlin's. The atlas has no streets, and
its rivers are too coarse for a map of a city.

== France's zones, 1940 to 1942 <zones>

From 1940 to 1942, a map can show France's `"Free Zone, France"` and `"Occupied Zone, France"`, drawn only when
asked, by their names with the country after a comma: other countries were occupied too. The map
writes the zone's name alone. A line `between` them is the demarcation line.

#example(```typ
#map(
  year: 1941,
  groups: (
    (legend: "Occupied zone", countries: "Occupied Zone, France"),
    (legend: "Free zone", countries: "Free Zone, France"),
  ),
  lines: (
    name: "Demarcation line",
    between: ("Free Zone, France", "Occupied Zone, France"),
  ),
  cities: ("Paris", "Vichy", "Lyon"),
  width: 6.5cm,
)
```)

The free zone was invaded on 11 November 1942: a map of 1942 shows the zones as they were before,
and 1943 and 1944 refuse them. Alsace and Moselle, annexed by the Reich, and Nord and
Pas-de-Calais, administered from Brussels, are in neither zone. The forbidden zones and Italy's
small zone in the Alps are not told apart.

== Names

A state is found by its name in any of the six languages, and written in the document's, as
every place (#link(atlas-manual)[notosaurus-atlas's manual], "Names in six languages"). Its
names come from Wikidata and OpenHistoricalMap: some states have them in only some of the six,
and keep the name given when the document's is lacking. A former name of a city (Königsberg,
Constantinople) is written as given.

= When a name is refused <refusals>

A name the atlas does not have stops the document, with a message saying what to write instead.
The messages below are the map's own; notosaurus-atlas's manual has the others.

A year out of the layers' years:

#refusal(`#map(year: 1700, countries: "France")`, `no borders of 1700 in the atlas: it has those of 1810–1813, 1814–1829, 1830–1847, 1848–1858, 1859–1870, 1871–1884, 1885–1913, 1914–1918, 1919–1937, 1938–1938, 1939–1939, 1940–1944, 1945–1946, 1947–1948, 1949–1952, 1953–1955, 1956–1958, 1959–1960, 1961–1963, 1964–1966, 1967–1970, 1971–1973, 1974–1978, 1979–1989, 1990–1991 and today's (from 1992); no year for another time`)

A state of the past without its year, and today's country in a year it was not a state:

#refusal(`#map(countries: "Austria-Hungary")`, `no country called "Austria-Hungary" in the atlas: "Austria-Hungary" is a state of the past in the atlas: year: a year of its time (the atlas has it in 1880, 1900, 1914); before 1810, today's countries on its land`)

#refusal(`#map(year: 1914, countries: "Poland")`, `no state called "Poland" in 1914 in the atlas: its land was then "Empire allemand", "Empire russe", "Autriche-Hongrie"; those, as they were named`)

= Performance <performance>

notosaurus-atlas-history is some 2.4 MB of data (4.9 MB unpacked), on top of notosaurus-atlas's
7 MB. A map of a past year reads its year's layer only, `borders/<year>.cbor` (some 0.1 MB), and
the rings of its period, `borders/rings-<first year>.cbor` (0.3 to 0.55 MB: a border unchanged
from one layer to the next, or two states' common border, stored once), besides the files
notosaurus-atlas's map reads; a document of many maps reads each file once.

= Data and licences <licences>

#table(
  columns: (auto, 1fr, auto),
  table.header[Source][What][Licence],
  [#link("https://www.openhistoricalmap.org/")[OpenHistoricalMap]], [the past's borders], [CC0; parts CC BY (below)],
  [#link("https://www.naturalearthdata.com/")[Natural Earth] 5.1.2],
  [the states OpenHistoricalMap lacks, made of today's countries and divisions; East Berlin's outer edge], [public domain],
  [#link("https://www.data.gouv.fr/datasets/ligne-de-demarcation")[Département de l'Ain]], [France's demarcation line, simplified],
  [#link("https://github.com/etalab/licence-ouverte/blob/master/LO.md")[Licence Ouverte 2.0]],
  [#link("https://www.wikidata.org/")[Wikidata]], [the past states' names], [CC0],
  [the package's `lib.typ` and `internal.typ`, the build tool], [the code], [MIT],
)

#grid(columns: (1fr, auto), column-gutter: 12pt, align: horizon,
  [#set par(justify: false)
  #natural-earth-credit Natural Earth's data is in the public domain: it asks no credit, and is
  given this one, as its #link("https://www.naturalearthdata.com/about/terms-of-use/")[terms of
  use] suggest.],
  natural-earth-logo(4.5cm))

Map data courtesy of the OpenHistoricalMap project, in the public domain unless otherwise noted.
OpenHistoricalMap is CC0, but its contributors took parts of some borders from sources of other
licences, as each says (its `license` tag). Those the package's borders hold, simplified, are
credited here (`tools/atlas-ohm-licences.json`; a build stops on one it doesn't credit):

#{
  let known = json("../tools/atlas-ohm-licences.json")
  let named = ("CC-BY-4.0": "CC BY 4.0", "CC-BY-3.0-IGO": "CC BY-IGO 3.0")
  set par(justify: false)
  set text(9pt)
  list(..known.sources.map(s => [#link(s.url)[#s.credit], #named.at(s.licence)]))
}

notosaurus-atlas-history is under `MIT AND CC0-1.0 AND CC-BY-4.0 AND CC-BY-3.0-IGO`: its code
MIT, its borders CC0 and public domain but for those parts, CC BY 4.0 and CC BY-IGO 3.0. Its
`NOTICE` says which of its files is under what, and the licences' texts ship with it.
notosaurus-atlas, which it imports, is under `MIT AND Unicode-3.0 AND CC0-1.0`. Versions up to 0.19.0 were
released under the GNU Affero General Public License v3.0 or later; notosaurus-atlas-history up
to 0.23.0's release candidates under `MIT AND GPL-3.0-only`, its borders derived in part from André Ourednik's
historical-basemaps (GPL-3.0).

= Its parameters <summary>

notosaurus-atlas-history's `map` takes every parameter of notosaurus-atlas's
(#link(atlas-manual)[its manual], "All the parameters"), and these:

#table(
  columns: (auto, 1fr, auto),
  table.header[Parameter][Takes][See],
  [`year`], [a whole number, 1810 to 1991; from 1992, today's world], [@years],
  [`groups`' `empire`], [a state of that year: it and every land it ruled], [@states],
)

`borders` is how this package gives its borders to notosaurus-atlas's map; a document never sets
it.
