// Flows: arrows from the Persian Gulf to Asia and Europe
#import "@preview/notosaurus-atlas:0.22.1": map
#set page(width: auto, height: auto, margin: 6pt)

#map(flows: (
  (from: "Saudi Arabia", to: "China", kind: "Crude oil"),
  (from: "Saudi Arabia", to: "Japan", kind: "Crude oil"),
  (from: "Saudi Arabia", to: "India", kind: "Crude oil"),
  (from: "Qatar", to: "United Kingdom", kind: "Liquefied gas"),
))
