// In German: Central Europe's rivers, the labels in the document's language
#import "@preview/notosaurus-atlas:0.23.0": map
#set page(width: auto, height: auto, margin: 6pt)
#set text(lang: "de")

#map(
  countries: ("DE", "PL", "CZ"),
  rivers: ("Rhine", "Danube", "Elbe", "Oder", "Weser"),
  cities: ("Berlin", "Hamburg", "Prague", "Wrocław"),
  width: 12cm, height: 10cm,
)
