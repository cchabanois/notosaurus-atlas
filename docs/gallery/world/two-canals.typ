// Sea routes through the Suez and Panama canals
#import "@preview/notosaurus-atlas:0.25.0": map
#set page(width: auto, height: auto, margin: 6pt)

#map(
  routes: (
    (legend: "Through Suez", places: ("Marseille", "Suez Canal", "Mumbai")),
    (legend: "Through Panama", places: ("New York", "Panama Canal", "San Francisco")),
  ),
  width: 16cm, height: 8cm,
)
