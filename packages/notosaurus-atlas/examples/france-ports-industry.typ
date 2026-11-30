// Icons: France's great ports and industrial cities, with a legend
#import "@preview/notosaurus-atlas:0.22.1": map
#set page(width: auto, height: auto, margin: 6pt)

#map(
  countries: ("France",),
  icons: (
    (icon: "harbor", at: "Marseille", label: "Port"),
    (icon: "harbor", at: "Le Havre", label: "Port"),
    (icon: "harbor", at: "Bordeaux", label: "Port"),
    (icon: "industry", at: "Lyon", label: "Industry"),
    (icon: "industry", at: "Lille", label: "Industry"),
    (icon: "airport", at: "Toulouse", label: "Aircraft industry"),
  ),
  cities: ("Paris",),
)
