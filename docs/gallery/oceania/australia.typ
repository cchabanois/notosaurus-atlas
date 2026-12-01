// Australia: the Murray–Darling basin, the inland rivers that run only in the rains dashed
#import "@preview/notosaurus-atlas:0.23.0": map
#set page(width: auto, height: auto, margin: 6pt)

#map(
  countries: ("Australia",),
  rivers: ("Murray", "Darling", "Murrumbidgee", "Cooper Creek", "Diamantina", "Georgina"),
  cities: ("Sydney", "Melbourne", "Adelaide", "Brisbane"),
  width: 13cm, height: 11cm,
)
