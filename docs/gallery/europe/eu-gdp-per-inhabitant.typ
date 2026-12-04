// The European Union's wealth: GDP per inhabitant, EU = 100, 75 the bound of its regional aid (shades; Eurostat, about 2022, rounded)
#import "@preview/notosaurus-atlas:0.23.0": map
#set page(width: auto, height: auto, margin: 6pt)

#map(shades: (values: (
  "Luxembourg": 261, "Ireland": 234, "Denmark": 137, "Netherlands": 129, "Austria": 125,
  "Belgium": 120, "Sweden": 120, "Germany": 117, "Finland": 109, "France": 102, "Malta": 102,
  "Italy": 96, "Slovenia": 92, "Cyprus": 92, "Czechia": 91, "Lithuania": 89, "Estonia": 87,
  "Spain": 85, "Poland": 79, "Portugal": 77, "Romania": 77, "Hungary": 77, "Latvia": 74,
  "Croatia": 73, "Slovakia": 68, "Greece": 67, "Bulgaria": 59,
), unit: "GDP per inhabitant, EU = 100", breaks: (75, 100, 125)), width: 12cm, height: 10cm)
