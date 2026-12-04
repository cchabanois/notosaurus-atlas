// The European Union's wealth: GDP per inhabitant, EU = 100, 75 the bound of its regional aid (shades; Eurostat tec00114, 2024)
#import "@preview/notosaurus-atlas:0.23.0": map
#set page(width: auto, height: auto, margin: 6pt)

// (GDP per inhabitant in purchasing power standards, EU27 = 100; Germany, France, Spain, Greece: provisional)
#map(shades: (values: (
  "Luxembourg": 244, "Ireland": 221, "Netherlands": 134, "Denmark": 127, "Austria": 119,
  "Belgium": 117, "Germany": 116, "Sweden": 112, "Malta": 110, "Finland": 102, "Cyprus": 99,
  "Italy": 98, "France": 98, "Spain": 91, "Slovenia": 90, "Czechia": 90, "Lithuania": 87,
  "Portugal": 82, "Poland": 79, "Estonia": 79, "Croatia": 78, "Romania": 77, "Hungary": 76,
  "Slovakia": 75, "Latvia": 69, "Greece": 68, "Bulgaria": 66,
), unit: "GDP per inhabitant, EU = 100", breaks: (75, 100, 125)), width: 12cm, height: 10cm)
