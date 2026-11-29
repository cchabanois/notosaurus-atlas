// France: its largest cities and four rivers
#import "@preview/notosaurus-atlas:0.21.0": map
#set page(width: auto, height: auto, margin: 6pt)

#map(
  countries: ("France",),
  cities: ("Paris", "Lyon", "Marseille", "Toulouse", "Bordeaux", "Nantes", "Strasbourg", "Lille"),
  rivers: ("Seine", "Loire", "Garonne", "Rhône"),
)
