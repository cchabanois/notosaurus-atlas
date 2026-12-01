// Across the 180th meridian: Fiji, a line and a zone the short way
#import "@preview/notosaurus-atlas:0.23.0": map
#set page(width: auto, height: auto, margin: 6pt)

#map(
  countries: ("Fiji",),
  lines: ((name: "Survey line", through: ((-16.0, 177.0), (-17.5, -178.5))),),
  points: ((name: "Suva", at: (-18.14, 178.44)),),
  width: 11cm, height: 8cm,
)
