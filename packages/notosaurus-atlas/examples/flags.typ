// Flags: each country's flag on it, with flagada (an icon-set of your own)
#import "@preview/notosaurus-atlas:0.25.1": map
#import "@preview/flagada:1.0.1": flag
#set page(width: auto, height: auto, margin: 6pt)

// A point's icon is its country's two-letter code, drawn as its flag; a thin edge, so that a
// white band shows on a white country
#let flags(word, size: 10pt) = box(stroke: 0.4pt + luma(140), flag(word, height: size * 1.1))

#map(
  countries: ("France", "Spain", "Portugal", "Italy", "Germany", "Poland"),
  labels: (countries: false),
  icon-set: flags,
  points: (
    (at: "France", icon: "FR"),
    (at: "Spain", icon: "ES"),
    (at: "Portugal", icon: "PT"),
    (at: "Italy", icon: "IT"),
    (at: "Germany", icon: "DE"),
    (at: "Poland", icon: "PL"),
  ),
)
