// Italy: its mountains, its plain, its volcanoes and the seas around it
#import "@preview/notosaurus-atlas:0.26.1": map
#set page(width: auto, height: auto, margin: 6pt)

#map(
  countries: "Italy",
  reliefs: ("Alps", "Apennines", "Po Valley", "Vesuvius", "Etna"),
  waters: ("Adriatic Sea", "Tyrrhenian Sea", "Ionian Sea", "Ligurian Sea"),
  cities: ("Rome", "Milan", "Naples"),
)
