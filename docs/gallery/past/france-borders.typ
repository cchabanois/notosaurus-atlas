// France's borders from 1815 to 1925: Nice and Savoy (1860), Alsace-Moselle lost (1871) and regained (1919)
#import "@preview/notosaurus-atlas-history:0.26.1": map
#set page(width: auto, height: auto, margin: 6pt)

#let france(year) = stack(spacing: 3pt, strong(str(year)),
  map(year: year, countries: "France", width: 5cm, height: 5cm))
#grid(columns: 4, gutter: 8pt, france(1815), france(1866), france(1880), france(1925))
