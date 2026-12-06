// France and its colonial empire: 1900, 1925, 1955 and 1963
#import "@preview/notosaurus-atlas-history:0.25.0": map
#set page(width: auto, height: auto, margin: 6pt)

#let empire(year) = stack(spacing: 3pt, strong(str(year)),
  map(year: year, groups: ((legend: "France and its colonies", empire: "France"),), width: 8cm, height: 4.5cm))
#grid(columns: 2, gutter: 8pt, ..(1900, 1925, 1955, 1963).map(empire))
