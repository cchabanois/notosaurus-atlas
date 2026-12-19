// The world's relief: the land in tints of its altitude, the ice sheets white, its great ranges named
#import "@preview/notosaurus-atlas:0.26.1": map
#set page(width: auto, height: auto, margin: 6pt)

#map(
  reliefs: ("Himalayas", "Andes", "Rocky Mountains", "Alps", "Sahara"),
  elevation: true,
  width: 16cm, height: 9cm,
)
