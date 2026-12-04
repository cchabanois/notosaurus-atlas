// In French: the density of France's régions, a choropleth (shades; INSEE, about 2020, rounded)
#import "@preview/notosaurus-atlas:0.23.0": map
#set page(width: auto, height: auto, margin: 6pt)
#set text(lang: "fr")

#map(
  countries: "France",
  shades: (values: (
    "Île-de-France": 1020, "Hauts-de-France": 189, "Grand Est": 96, "Normandie": 112,
    "Bretagne": 124, "Pays de la Loire": 118, "Centre-Val de Loire": 66,
    "Bourgogne-Franche-Comté": 59, "Nouvelle-Aquitaine": 72, "Auvergne-Rhône-Alpes": 115,
    "Occitanie": 82, "Provence-Alpes-Côte d'Azur": 162, "Corse": 40,
  ), unit: "habitants par km²", breaks: (75, 100, 150)),
  width: 10cm, height: 9cm,
)
