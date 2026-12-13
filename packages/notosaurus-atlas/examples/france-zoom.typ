// Zoom insets: places too close to be told apart, enlarged under the map
#import "@preview/notosaurus-atlas:0.26.1": map
#set page(width: auto, height: auto, margin: 6pt)
#set text(lang: "fr")

#map(
  countries: "France",
  cities: ("Paris", "Roissy", "La Défense", "Rungis", "Le Havre", "Lyon", "Marseille", "Toulouse"),
)
