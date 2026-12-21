#let shapes = json("shapes.geojson")
#map(countries: ("France",), zones: ((legend: "Area", shape: shapes),), points: ((shape: shapes, key: "name", icon: "castle", legend: "Camps"),), lines: ((name: "Track", shape: shapes),))
