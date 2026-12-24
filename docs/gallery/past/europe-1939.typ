// Europe on the 31st of August 1939, the eve of the Second World War
#import "@preview/notosaurus-atlas-history:0.31.0": map
#set page(width: auto, height: auto, margin: 6pt)

#map(year: 1939, frame: "Europe", groups: (
  (legend: "German Reich", countries: "Third Reich"),
  (legend: "Italy", countries: "Italy"),
  (legend: "Soviet Union", countries: "Soviet Union"),
  (legend: "Poland", countries: "Poland"),
), cities: ("Berlin", "Warsaw", "Prague", "Moscow"), width: 12cm, height: 10cm)
