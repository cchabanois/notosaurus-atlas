// The Alps: Switzerland's rivers and the lakes they cross
#import "@preview/notosaurus-atlas:0.23.0": map
#set page(width: auto, height: auto, margin: 6pt)

#map(
  countries: ("Switzerland",),
  rivers: ("Rhine", "Rhône", "Aare", "Inn"),
  cities: ("Bern", "Geneva", "Zurich", "Basel"),
  width: 12cm, height: 8cm,
)
