# notosaurus-atlas-history

School maps of a past year for Typst: the map of
[notosaurus-atlas](https://github.com/cchabanois/notosaurus-atlas/tree/v0.32.0/packages/notosaurus-atlas),
with the borders of any year from 1810 to 1991.

Its `map` is notosaurus-atlas's, the same in every way. `year` draws the states of that year:
their borders, their names, and the colonies with their empire. Made for
[Notosaurus](https://github.com/cchabanois/notosaurus), it works in any Typst document. The
[manual](https://cchabanois.github.io/notosaurus-atlas/manual-history.pdf) teaches what the past
adds (every other parameter is in
[notosaurus-atlas's](https://cchabanois.github.io/notosaurus-atlas/manual.pdf)), and the
[gallery](https://cchabanois.github.io/notosaurus-atlas/gallery.html) shows every example with its
code.

## Quick start

The package is not on Typst Universe yet: download `notosaurus-atlas-history-0.32.0.tar.gz` from
the [releases](https://github.com/cchabanois/notosaurus-atlas/releases) and unpack it as a local
package in `{data-dir}/typst/packages/preview/notosaurus-atlas-history/0.32.0/`. On Linux,
`{data-dir}` is `~/.local/share`. [Typst's local packages](https://github.com/typst/packages#local-packages)
gives it for other systems. notosaurus-atlas, which it imports at the same version, is on Typst
Universe: Typst downloads it. Then import its map function and draw a past year:

```typ
#import "@preview/notosaurus-atlas-history:0.32.0": map

#map(year: 1938, countries: "Czechoslovakia", cities: "Prague")
```

## Examples

Two alliances in 1914:

![Europe in 1914: the Triple Entente and the Triple Alliance](examples/europe-1914.png)

```typ
#import "@preview/notosaurus-atlas-history:0.32.0": map
#set page(width: auto, height: auto, margin: 6pt)

#map(year: 1914, groups: (
  (legend: "Triple Entente", countries: ("France", "United Kingdom", "Russia")),
  (legend: "Triple Alliance", countries: ("Germany", "Austria-Hungary", "Italy")),
))
```

An empire and every land it ruled, framed on a continent:

![Africa in 1900: the colonial empires](examples/africa-1900.png)

```typ
#import "@preview/notosaurus-atlas-history:0.32.0": map
#map(year: 1900, frame: "Africa", groups: (
  (legend: "British Empire", empire: "United Kingdom"),
  (legend: "French Empire", empire: "France"),
  (legend: "German Empire", empire: "Germany"),
  (legend: "Portuguese Empire", empire: "Portugal"),
  (legend: "Congo Free State", countries: "Congo Free State"),
  (legend: "Italian Empire", empire: "Italy"),
  (legend: "Spanish Empire", empire: "Spain"),
))
```

States by their names at the time:

![Germany in 1946: the four occupation zones](examples/germany-1946.png)

```typ
#import "@preview/notosaurus-atlas-history:0.32.0": map
#map(year: 1946, groups: (
  (legend: "American zone", countries: "American occupation zone in Germany"),
  (legend: "British zone", countries: "British occupation zone in Germany"),
  (legend: "French zone", countries: "French occupation zone in Germany"),
  (legend: "Soviet zone", countries: "Soviet occupation zone of Germany"),
), cities: ("Berlin", "Hamburg", "Munich", "Frankfurt"))
```

The Cold War's blocs:

![Europe in 1960: NATO and the Warsaw Pact](examples/europe-1960.png)

```typ
#import "@preview/notosaurus-atlas-history:0.32.0": map
#map(year: 1960, frame: "Europe", groups: (
  (legend: "NATO", countries: ("United States", "Canada", "United Kingdom", "France", "Belgium",
    "Netherlands", "Luxembourg", "Norway", "Denmark", "Iceland", "Portugal", "Italy", "Greece",
    "Turkey", "West Germany")),
  (legend: "Warsaw Pact", countries: ("Soviet Union", "Poland", "East Germany", "Czechoslovakia",
    "Hungary", "Romania", "Bulgaria", "Albania")),
))
```

After the Congress of Vienna:

![Europe in 1815: the Holy Alliance](examples/europe-1815.png)

```typ
#import "@preview/notosaurus-atlas-history:0.32.0": map
#map(year: 1815, groups: (
  (legend: "Holy Alliance", countries: ("Russia", "Austria", "Prussia")),
), cities: ("Vienna", "Paris", "London"))
```

## The years

`year` takes any year from 1810 to 1991. The atlas has twenty-five layers of borders, nine of them for
decolonisation, its waves one by one. Each was taken on one day of its year and stands for the
years around it, a few at most from 1945 to 1978 (1985's: 1979–1989):

| Layer | Stands for | What it shows |
| --- | --- | --- |
| 1812 | 1810–1813 | Napoleon's Empire at its largest |
| 1815 | 1814–1829 | the Congress of Vienna's Europe |
| 1840 | 1830–1847 | Belgium, Greece and Latin America's states; California Mexico's, Texas a republic |
| 1850 | 1848–1858 | California the United States', before Italy's unity |
| 1866 | 1859–1870 | Italy made, Germany not yet |
| 1880 | 1871–1884 | after Germany's unity, before Africa's partition |
| 1900 | 1885–1913 | Africa partitioned |
| 1914 | 1914–1918 | the First World War's Europe |
| 1925 | 1919–1937 | between the wars |
| 1938 | 1938 | after the Anschluss, before Munich |
| 1939 | 1939 | Europe on the eve of the war, the 31st of August |
| 1942 | 1940–1944 | Europe under Germany, Asia under Japan |
| 1946 | 1945–1946 | Germany's four zones |
| 1948 | 1947–1948 | India and Pakistan, Burma, Ceylon, Israel |
| 1950 | 1949–1952 | the two Germanies, the People's Republic of China, Indonesia |
| 1955 | 1953–1955 | Indochina's states, the two Vietnams |
| 1957 | 1956–1958 | Sudan, Morocco, Tunisia, Ghana |
| 1960 | 1959–1960 | the Cold War, before Africa's independences of that summer |
| 1963 | 1961–1963 | Africa's independences, Algeria |
| 1965 | 1964–1966 | Kenya, Zambia, Malawi, the Gambia |
| 1969 | 1967–1970 | Botswana, Lesotho, Mauritius, Swaziland, Equatorial Guinea |
| 1972 | 1971–1973 | Bangladesh, the Gulf's emirates |
| 1976 | 1974–1978 | the Portuguese Empire's end |
| 1985 | 1979–1989 | the Cold War's last years |
| 1990 | 1990–1991 | Germany one again, before the Soviet Union's end |

From 1992 on, `year` draws today's countries. A year before 1810 stops the map with a message
listing the years the atlas has.

A state is named as it was then, in any of the six languages (`"Austria-Hungary"`,
`"Autriche-Hongrie"`), or by the usual name of today's country on its land when that is the
state's own (`"Russia"` for the Russian Empire). If today's country was then another state's
land, the error names the states that were there. A map of a past year takes no `regions`: the
atlas's regions are today's; nor `cities: (largest: 5)`, nor a part of the world (`"East Asia"`):
both are today's countries'. A group's `empire: "France"` holds the state and every land it ruled that year: its
colonies and protectorates. Its labels follow the document's language (`lang: auto`), states included ("Austria-Hungary" in an
English document, "Österreich-Ungarn" in a German one). From 1949 to 1989, `"West Berlin"` and `"East Berlin"` are
shown by their names too, the map framed on the city, and a line `between: ("West Berlin", "East Germany")` draws the
Wall all round West Berlin (East Berlin's outer edge is today's Berlin's). From 1940 to 1942, so are France's
`"Free Zone, France"` and `"Occupied Zone, France"`, the demarcation line `between` them. Every other parameter is notosaurus-atlas's: see its
[README](https://github.com/cchabanois/notosaurus-atlas/tree/v0.32.0/packages/notosaurus-atlas#readme).

## Data and licences

The package is under `MIT AND CC0-1.0 AND CC-BY-4.0 AND CC-BY-3.0-IGO`:

- The code (`lib.typ`, `internal.typ`) is under the MIT License (`LICENSE`).
- The borders (`borders/`) come from [OpenHistoricalMap](https://www.openhistoricalmap.org/):
  map data courtesy of the OpenHistoricalMap project, in the public domain unless otherwise
  noted. Parts of some borders its contributors took from sources under CC BY 4.0 (Spain's IGN,
  Slovenia's GURS, Norway's Kartverket, Italy's ISTAT, the Flanders Marine Institute) and CC
  BY-IGO (OCHA's Common Operational Datasets): each credited in `NOTICE`, the licences' texts
  in `LICENSE-CC-BY-4.0` and `LICENSE-CC-BY-3.0-IGO`.
- The states OpenHistoricalMap lacks are made of today's countries and first-level divisions of
  Natural Earth, named by Wikidata; East Berlin is today's Berlin less West Berlin.
- France's demarcation line: [Ligne de démarcation](https://www.data.gouv.fr/datasets/ligne-de-demarcation),
  Département de l'Ain, simplified ([Licence Ouverte 2.0](https://github.com/etalab/licence-ouverte/blob/master/LO.md),
  compatible with CC BY 4.0).
- The borders are cut to the land of [Natural Earth](https://www.naturalearthdata.com/) (public
  domain).
- The states' names come from [Wikidata](https://www.wikidata.org/) (CC0).

Made with Natural Earth. Free vector and raster map data @ [naturalearthdata.com](https://www.naturalearthdata.com/).

`NOTICE` says which file is under what. Versions up to 0.23.0's release candidates were under `MIT AND GPL-3.0-only`,
their borders derived in part from André Ourednik's historical-basemaps (GPL-3.0); they stay so.

Source, build and tests: https://github.com/cchabanois/notosaurus-atlas
