// India and Pakistan in 1950, after the partition: Pakistan in two parts
#import "@preview/notosaurus-atlas-history:0.26.1": map
#set page(width: auto, height: auto, margin: 6pt)

#map(year: 1950, groups: (
  (legend: "India", countries: "India"),
  (legend: "Pakistan", countries: "Pakistan"),
), cities: ("New Delhi", "Karachi", "Lahore", "Calcutta", "Dacca", "Bombay"))
