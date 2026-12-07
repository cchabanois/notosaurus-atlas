// Iberia: its rivers, their reservoirs drawn as their water
#import "@preview/notosaurus-atlas:0.26.0": map
#set page(width: auto, height: auto, margin: 6pt)

#map(
  countries: ("Spain", "Portugal"),
  cities: ("Madrid", "Lisbon", "Barcelona", "Seville", "Porto"),
  rivers: ("Tagus", "Douro", "Ebro", "Guadalquivir", "Guadiana"),
  width: 12cm, height: 9cm,
)
