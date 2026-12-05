// In Spanish: the Paraná, the Paraguay and the Uruguay
#import "@preview/notosaurus-atlas:0.24.0": map
#set page(width: auto, height: auto, margin: 6pt)
#set text(lang: "es")

#map(
  countries: ("Argentina", "Uruguay", "Paraguay"),
  rivers: ("Paraná", "Paraguay", "Uruguay"),
  cities: ("Buenos Aires", "Montevideo", "Asunción", "Rosario"),
  width: 11cm, height: 12cm,
)
