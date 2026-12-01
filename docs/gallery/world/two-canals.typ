// Sea routes through the Suez and Panama canals
#import "@preview/notosaurus-atlas:0.23.0": map
#set page(width: auto, height: auto, margin: 6pt)

#map(
  routes: (
    (name: "Through Suez", places: ("Marseille", "Suez Canal", "Mumbai")),
    (name: "Through Panama", places: ("New York", "Panama Canal", "San Francisco")),
  ),
  width: 16cm, height: 8cm,
)
