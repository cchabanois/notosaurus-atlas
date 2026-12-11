// The United States' megalopolises: zones round their cities
#import "@preview/notosaurus-atlas:0.26.1": map
#set page(width: auto, height: auto, margin: 6pt)

#map(
  countries: "United States",
  zones: (
    (legend: "BosWash", places: ("Boston", "New York", "Philadelphia", "Baltimore", "Washington")),
    (legend: "ChiPitts", places: ("Chicago", "Detroit", "Cleveland", "Pittsburgh")),
    (legend: "SanSan", places: ("San Francisco", "Los Angeles", "San Diego")),
  ),
  cities: ("New York", "Chicago", "Los Angeles"),
  insets: false,
  width: 14cm, height: 8cm,
)
