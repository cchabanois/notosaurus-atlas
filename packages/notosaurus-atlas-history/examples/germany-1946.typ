// Germany in 1946: the four occupation zones
#import "@preview/notosaurus-atlas-history:0.20.0": map
#set page(width: auto, height: auto, margin: 6pt)

#map(year: 1946, groups: (
  (name: "American zone", countries: ("American occupation zone in Germany",)),
  (name: "British zone", countries: ("British occupation zone in Germany",)),
  (name: "French zone", countries: ("French occupation zone in Germany",)),
  (name: "Soviet zone", countries: ("Soviet occupation zone of Germany",)),
), cities: ("Berlin", "Hamburg", "Munich", "Frankfurt"))
