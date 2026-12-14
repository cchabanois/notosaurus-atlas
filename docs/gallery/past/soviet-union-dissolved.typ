// The Soviet Union in 1989, its fifteen republics independent in 1992
#import "@preview/notosaurus-atlas-history:0.25.1": map
#set page(width: auto, height: auto, margin: 6pt)

#grid(columns: 2, column-gutter: 10pt,
  map(year: 1989, groups: (
    (legend: "Soviet Union", countries: "Soviet Union"),
  ), cities: "Moscow", frame: "Russia", width: 9cm, height: 5cm),
  map(year: 1992, groups: (
    (legend: "Russia", countries: "Russia"),
    (legend: "The other fourteen republics", countries: ("Ukraine", "Belarus", "Moldova", "Estonia",
      "Latvia", "Lithuania", "Georgia", "Armenia", "Azerbaijan", "Kazakhstan", "Uzbekistan",
      "Turkmenistan", "Kyrgyzstan", "Tajikistan")),
  ), cities: "Moscow", frame: "Russia", width: 9cm, height: 5cm),
)
