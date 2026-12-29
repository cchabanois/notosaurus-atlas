// France in 1941: its free and occupied zones, and the demarcation line between them
#import "@preview/notosaurus-atlas-history:0.32.0": map
#set page(width: auto, height: auto, margin: 6pt)

#map(year: 1941, groups: (
  (legend: "Occupied zone", countries: "Occupied Zone, France"),
  (legend: "Free zone", countries: "Free Zone, France"),
), lines: (name: "Demarcation line", between: ("Free Zone, France", "Occupied Zone, France")),
  cities: ("Paris", "Vichy", "Lyon", "Bordeaux", "Marseille", "Lille", "Strasbourg"), width: 11cm)
