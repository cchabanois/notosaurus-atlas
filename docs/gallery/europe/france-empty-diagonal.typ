// In French: France's empty diagonal, a zone of its own outline
#import "@preview/notosaurus-atlas:0.25.0": map
#set page(width: auto, height: auto, margin: 6pt)
#set text(lang: "fr")

#map(
  countries: "France",
  zones: ((legend: "Diagonale du vide", around: (
    (49.6, 4.4), (49.4, 5.9), (47.6, 5.1), (45.6, 3.9), (44.3, 2.6), (43.5, -0.1),
    (44.4, -1.0), (45.3, 1.0), (46.8, 2.7), (48.7, 3.5),
  )),),
  cities: ("Paris", "Lyon", "Bordeaux", "Clermont-Ferrand", "Dijon", "Limoges"),
)
