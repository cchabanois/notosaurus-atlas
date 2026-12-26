// The Berlin Wall in 1985: all round West Berlin, in the middle of East Germany
#import "@preview/notosaurus-atlas-history:0.32.0": map
#set page(width: auto, height: auto, margin: 6pt)

#map(year: 1985, groups: (
  (legend: "West Berlin", countries: "West Berlin"),
  (legend: "East Berlin", countries: "East Berlin"),
), lines: (
  name: "Berlin Wall", style: "wall", between: ("West Berlin", "East Germany"),
), cities: "Potsdam", scale: true, width: 12cm, height: 10cm)
