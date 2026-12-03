// The manuals' style (docs/manual.typ, notosaurus-atlas's; docs/manual-history.typ,
// notosaurus-atlas-history's): their pages, headings, title page, and the examples and refusals
// they show
#let accent = rgb("#0b6aa8")

// Natural Earth's credit, its long text and its logo (both as its terms of use suggest:
// https://www.naturalearthdata.com/about/terms-of-use/; it asks none, its data public domain)
#let natural-earth-credit = [Made with Natural Earth. Free vector and raster map data @ naturalearthdata.com.]
#let natural-earth-logo(width) = link("https://www.naturalearthdata.com/",
  image("natural-earth.png", width: width, alt: "Made with Natural Earth. Free vector and raster map data @ naturalearthdata.com."))

// A manual: `package` its name, `version` the packages', `cover` the title page's maps
#let manual(package: "", tagline: "", version: "", cover: none, body) = {
  set document(title: package + ": the manual", author: "Chabanois Cédric")
  set page(
    paper: "a4",
    margin: (x: 2cm, top: 2cm, bottom: 2.2cm),
    numbering: "1",
    footer: context if counter(page).get().first() > 1 {
      set text(8.5pt, fill: luma(110))
      [#package #version — the manual #h(1fr) #counter(page).display()]
    },
  )
  set text(font: "Libertinus Serif", size: 10.5pt, lang: "en")
  set par(justify: true, leading: 0.62em)
  set heading(numbering: "1.1")
  show heading: set text(font: "DejaVu Sans", weight: "bold")
  show heading.where(level: 1): it => {
    pagebreak(weak: true)
    set text(17pt, fill: accent)
    block(below: 1em, it)
  }
  show heading.where(level: 2): set text(12pt)
  show heading.where(level: 3): set text(10.5pt)
  show raw: set text(font: "DejaVu Sans Mono", size: 8.5pt)
  show raw.where(block: true): it => block(
    fill: luma(246), stroke: 0.5pt + luma(220), radius: 3pt, inset: 7pt, width: 100%, it,
  )
  show link: it => text(fill: accent, it)
  set table(stroke: 0.5pt + luma(200), inset: 5pt)
  show table.cell.where(y: 0): set text(weight: "bold")

  page(numbering: none, {
    v(2.5cm)
    text(font: "DejaVu Sans", 30pt, weight: "bold", fill: accent, package)
    v(4pt)
    text(14pt, tagline)
    v(6pt)
    text(11pt, fill: luma(90))[The manual of #package, version #version]
    v(1.2cm)
    set par(justify: false)
    align(center, cover)
    v(1fr)
    set text(9.5pt, fill: luma(70))
    grid(columns: (1fr, auto), column-gutter: 12pt, align: bottom,
      [#set par(justify: false)
      Every map in this manual is drawn by the code printed beside it, when the manual is compiled.\
      Source, releases and gallery: #link("https://github.com/cchabanois/notosaurus-atlas") ·
      #link("https://cchabanois.github.io/notosaurus-atlas/")],
      natural-earth-logo(4.2cm))
  })

  outline(depth: 2, indent: 1.2em)
  body
}

// An example: its code, and the map it draws (the same text, evaluated with `scope`: the
// manual's `map` and `population`); `beside`: the map to the right of the code, else under it
#let example(code, scope: (:), beside: true) = {
  set par(justify: false)
  let drawn = eval(code.text, mode: "markup", scope: scope)
  let source = raw(code.text, lang: "typ", block: true)
  block(breakable: false, above: 1.1em, below: 1.3em, if beside {
    grid(columns: (1fr, auto), column-gutter: 10pt, align: top, source, drawn)
  } else {
    stack(spacing: 8pt, source, align(center, drawn))
  })
}

// A refusal: the code, and the message Typst stops with (the test checks it is the map's own)
#let refusal(code, message) = block(breakable: false, above: 0.9em, below: 0.9em, {
  set par(justify: false)
  raw(code.text, lang: "typ", block: true)
  block(inset: (left: 10pt), stroke: (left: 2pt + rgb("#b52020")), text(9pt, message.text))
})

#let parameter(name) = raw(name)
