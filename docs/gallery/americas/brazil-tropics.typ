// Brazil between the equator and the Tropic of Capricorn, with its scale
#import "@preview/notosaurus-atlas:0.23.0": map
#set page(width: auto, height: auto, margin: 6pt)

#map(
  countries: ("Brazil",),
  cities: ("Brasília", "São Paulo", "Rio de Janeiro", "Manaus", "Belém"),
  rivers: ("Amazon",),
  parallels: true,
  scale: true,
  width: 11cm, height: 9cm,
)
