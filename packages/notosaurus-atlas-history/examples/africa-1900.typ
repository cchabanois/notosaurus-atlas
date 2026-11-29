// Africa in 1900: the colonial empires
#import "@preview/notosaurus-atlas-history:0.21.0": map
#set page(width: auto, height: auto, margin: 6pt)

#map(year: 1900, frame: "Africa", groups: (
  (name: "British Empire", empire: "United Kingdom"),
  (name: "French Empire", empire: "France"),
  (name: "German Empire", empire: "Germany"),
  (name: "Portuguese Empire", empire: "Portugal"),
  (name: "Congo Free State", countries: ("Congo Free State",)),
  (name: "Italian Empire", empire: "Italy"),
  (name: "Spanish Empire", empire: "Spain"),
))
