// Icons of your own: icon-set drawing cathedrals and castles with a font's symbols
#import "@preview/notosaurus-atlas:0.24.0": map
#set page(width: auto, height: auto, margin: 6pt)

#let symbols(word, size: 10pt) = {
  let glyph = (cathedral: "✝", castle: "♜").at(word, default: none)
  if glyph == none { box(width: 0pt) } else { box(width: size, height: size, align(center + horizon,
    text(size: size, font: "DejaVu Sans", fill: rgb("#5b2a86"), glyph))) }
}
#map(countries: "France", icon-set: symbols, points: (
  (at: "Reims", icon: "cathedral", legend: "Cathedral"),
  (at: "Chartres", icon: "cathedral", legend: "Cathedral"),
  (at: "Amiens", icon: "cathedral", legend: "Cathedral"),
  (at: "Strasbourg", icon: "cathedral", legend: "Cathedral"),
  (at: (47.62, 1.52), icon: "castle", legend: "Castle", name: "Chambord"),
  (at: (47.32, 1.07), icon: "castle", legend: "Castle", name: "Chenonceau"),
  (at: (48.80, 2.12), icon: "castle", legend: "Castle", name: "Versailles"),
))
