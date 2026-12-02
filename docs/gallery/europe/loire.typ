// The Loire, located: a small map of Western Europe in a corner, the map's frame in red
#import "@preview/notosaurus-atlas:0.23.0": map
#set page(width: auto, height: auto, margin: 6pt)

#map(
  rivers: ("Loire",),
  cities: ("Orléans", "Tours", "Angers", "Nantes"),
  locator: true,
  width: 11cm, height: 7cm,
)
