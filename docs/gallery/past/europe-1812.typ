// Europe in June 1812: Napoleon's Empire at its largest, before the campaign in Russia
#import "@preview/notosaurus-atlas-history:0.32.0": map
#set page(width: auto, height: auto, margin: 6pt)

#map(year: 1812, frame: "Europe", groups: (
  (legend: "French Empire", countries: "French Empire"),
  (legend: "States ruled by Napoleon or his family", countries: (
    "Kingdom of Italy", "Kingdom of Naples", "Kingdom of Westphalia", "Grand Duchy of Berg", "Spain")),
  (legend: "United Kingdom", countries: "United Kingdom"),
), cities: ("Paris", "Rome", "Hamburg", "Madrid"), width: 12cm, height: 10cm)
