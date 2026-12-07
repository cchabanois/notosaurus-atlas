// Europe in 1871: Germany and Italy unified
#import "@preview/notosaurus-atlas-history:0.26.0": map
#set page(width: auto, height: auto, margin: 6pt)

#map(year: 1871, frame: "Europe", groups: (
  (legend: "German Empire", countries: "German Empire"),
  (legend: "Kingdom of Italy", countries: "Kingdom of Italy"),
), cities: ("Berlin", "Rome", "Paris", "Vienna"))
