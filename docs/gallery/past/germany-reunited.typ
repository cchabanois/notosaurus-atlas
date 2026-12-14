// Germany in 1989 and in 1992: two states, then one
#import "@preview/notosaurus-atlas-history:0.25.1": map
#set page(width: auto, height: auto, margin: 6pt)

#grid(columns: 2, column-gutter: 10pt,
  map(year: 1989, groups: (
    (legend: "West Germany", countries: "West Germany"),
    (legend: "East Germany", countries: "East Germany"),
  ), cities: ("Bonn", "Berlin", "Hamburg", "Munich", "Leipzig"), width: 7cm),
  map(year: 1992, groups: (
    (legend: "Germany", countries: "Germany"),
  ), cities: ("Berlin", "Bonn", "Hamburg", "Munich", "Leipzig"), width: 7cm),
)
