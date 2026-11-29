// Values: the largest cities, sized by their population
#import "@preview/notosaurus-atlas:0.20.0": map
#set page(width: auto, height: auto, margin: 6pt)

#map(
  cities: ("Tokyo", "Delhi", "Shanghai", "São Paulo", "Mexico City", "Cairo", "Mumbai", "New York", "Lagos", "Paris"),
  values: "population",
  unit: "million people",
)
