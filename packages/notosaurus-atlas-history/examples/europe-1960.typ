// Europe in 1960: NATO and the Warsaw Pact
#import "@preview/notosaurus-atlas-history:0.26.1": map
#set page(width: auto, height: auto, margin: 6pt)

#map(year: 1960, frame: "Europe", groups: (
  (legend: "NATO", countries: ("United States", "Canada", "United Kingdom", "France", "Belgium",
    "Netherlands", "Luxembourg", "Norway", "Denmark", "Iceland", "Portugal", "Italy", "Greece",
    "Turkey", "West Germany")),
  (legend: "Warsaw Pact", countries: ("Soviet Union", "Poland", "East Germany", "Czechoslovakia",
    "Hungary", "Romania", "Bulgaria", "Albania")),
))
