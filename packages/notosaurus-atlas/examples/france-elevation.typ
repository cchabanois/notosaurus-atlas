// France's relief: the land in tints of its altitude, its mountains, rivers and cities named
#import "@preview/notosaurus-atlas:0.31.0": map
#set page(width: auto, height: auto, margin: 6pt)

#map(
  countries: "France",
  cities: ("Paris", "Lyon", "Marseille", "Toulouse", "Bordeaux"),
  rivers: ("Seine", "Loire", "Garonne", "Rhône"),
  reliefs: ("Alps", "Pyrenees", "Massif Central", "Jura", "Vosges", "Armorican Massif", "Paris Basin"),
  elevation: true,
)
