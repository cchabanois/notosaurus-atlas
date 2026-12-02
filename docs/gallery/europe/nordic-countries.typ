// Norway, Sweden and Finland, and the seas around them
#import "@preview/notosaurus-atlas:0.23.0": map
#set page(width: auto, height: auto, margin: 6pt)

#map(
  countries: ("Norway", "Sweden", "Finland"),
  cities: ("Oslo", "Stockholm", "Helsinki", "Bergen", "Gothenburg"),
  waters: ("Baltic Sea", "Gulf of Bothnia"),
  reliefs: ("Scandinavian Mountains",),
)
