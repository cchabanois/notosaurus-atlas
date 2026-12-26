// France's relief: the land in tints of its altitude, its mountains and rivers named, in French
#import "@preview/notosaurus-atlas:0.32.0": map
#set page(width: auto, height: auto, margin: 6pt)
#set text(lang: "fr")

#map(
  countries: "France",
  rivers: ("Seine", "Loire", "Garonne", "Rhône", "Rhin"),
  reliefs: ("Alpes", "Pyrénées", "Massif central", "Jura", "Vosges", "Massif armoricain", "Bassin parisien", "Bassin aquitain"),
  cities: ("Paris", "Lyon", "Marseille", "Toulouse", "Bordeaux"),
  elevation: true,
  width: 12cm, height: 11cm,
)
