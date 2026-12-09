// In French: the density of France's régions, a choropleth (shades; Eurostat demo_r_d3dens, 2024, from INSEE)
#import "@preview/notosaurus-atlas:0.26.0": map
#set page(width: auto, height: auto, margin: 6pt)
#set text(lang: "fr")

#map(
  countries: "France",
  shades: (values: (
    "Île-de-France": 1048, "Hauts-de-France": 188, "Grand Est": 97, "Normandie": 112,
    "Bretagne": 127, "Pays de la Loire": 122, "Centre-Val de Loire": 66,
    "Bourgogne-Franche-Comté": 59, "Nouvelle-Aquitaine": 74, "Auvergne-Rhône-Alpes": 117,
    "Occitanie": 85, "Provence-Alpes-Côte d'Azur": 169, "Corse": 42,
  ), unit: "habitants par km²", breaks: (75, 100, 150)),
  width: 10cm, height: 9cm,
)
