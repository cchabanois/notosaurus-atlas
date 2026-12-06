// Flows from parts of the world: the Atlantic triangular trade
#import "@preview/notosaurus-atlas:0.25.0": map
#set page(width: auto, height: auto, margin: 6pt)

#map(
  flows: (
    (from: "Europe", to: "West Africa", legend: "Goods", label: "Cloth, weapons"),
    (from: "West Africa", to: "Caribbean", legend: "People", value: 12, label: "Enslaved Africans"),
    (from: "Caribbean", to: "Europe", legend: "Goods", label: "Sugar, cotton"),
  ),
  width: 14cm, height: 9cm,
)
