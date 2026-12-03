// The map's links as the page shows them (demo.js): Typst writes a link as written
// (#link("…")), and a shared map's code is anyone's (#code=…); a link that is not http(s) or a
// place in the page (#…) would run as the page's when clicked (javascript:…): left out. Pure
// but for the elements given: links.test.mjs.

// Whether a link's address may stay: http(s), or a place in the page
export const safeHref = value => /^\s*(?:https?:|#)/i.test(value);

// Every href (href, xlink:href) under `root` that is not safe, removed; how many
export function dropUnsafeLinks(root) {
  let dropped = 0;
  for (const element of [root, ...root.querySelectorAll("*")]) {
    for (const attribute of [...element.attributes]) {
      if (attribute.localName === "href" && !safeHref(attribute.value)) {
        element.removeAttributeNode(attribute);
        dropped++;
      }
    }
  }
  return dropped;
}
