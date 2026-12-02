// In French: Canada, its provinces and the St. Lawrence
#import "@preview/notosaurus-atlas:0.23.0": map
#set page(width: auto, height: auto, margin: 6pt)
#set text(lang: "fr")

#map(
  countries: ("Canada",),
  regions: ("Québec", "Ontario", "Colombie-Britannique", "Alberta", "Saskatchewan", "Manitoba",
    "Nouveau-Brunswick", "Nouvelle-Écosse", "Île-du-Prince-Édouard", "Terre-Neuve-et-Labrador"),
  rivers: ("Saint-Laurent",),
  cities: ("Ottawa", "Montréal", "Québec", "Toronto", "Vancouver"),
  width: 14cm, height: 9cm,
)
