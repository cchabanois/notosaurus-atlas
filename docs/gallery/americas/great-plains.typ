// The Great Plains: the Missouri's and the Arkansas's tributaries
#import "@preview/notosaurus-atlas:0.23.0": map
#set page(width: auto, height: auto, margin: 6pt)

#map(
  countries: ("United States",),
  frame: ("US-MT", "US-TX", "US-ND"),
  rivers: ("Missouri", "Milk", "Platte", "Arkansas", "Cimarron", "Red", "Trinity"),
  cities: ("Denver", "Dallas", "Kansas City", "Omaha"),
  width: 11cm, height: 12cm,
)
