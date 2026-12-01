// Framed on a part of the world: Eastern Europe, the Volga and its reservoirs
#import "@preview/notosaurus-atlas:0.23.0": map
#set page(width: auto, height: auto, margin: 6pt)

#map(
  frame: "Eastern Europe",
  cities: ("Moscow", "Kazan", "Samara", "Volgograd", "Kyiv"),
  rivers: ("Volga", "Kama", "Don", "Dnieper"),
  width: 12cm, height: 10cm,
)
