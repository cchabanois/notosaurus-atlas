// The Iron Curtain in 1985: the border between the two blocs, from the Baltic to Austria
#import "@preview/notosaurus-atlas-history:0.31.0": map
#set page(width: auto, height: auto, margin: 6pt)

#map(year: 1985, frame: ("West Germany", "Poland", "Italy", "Bulgaria"), groups: (
  (legend: "NATO", countries: ("United States", "Canada", "United Kingdom", "France", "West Germany",
    "Belgium", "Netherlands", "Luxembourg", "Norway", "Denmark", "Iceland", "Portugal", "Spain",
    "Italy", "Greece", "Turkey")),
  (legend: "Warsaw Pact", countries: ("Soviet Union", "Poland", "East Germany", "Czechoslovakia",
    "Hungary", "Romania", "Bulgaria")),
), lines: (
  (name: "Iron Curtain", style: "wall", between: (
    ("West Germany", "Austria"),
    ("East Germany", "Czechoslovakia", "Hungary"),
  )),
), cities: ("Berlin", "Vienna", "Prague", "Budapest"), width: 12cm, height: 10cm)
