// The map's links (links.js): node --test tools/demo/links.test.mjs (tests/test_docs.py runs it)
import { test } from "node:test";
import assert from "node:assert/strict";
import { safeHref, dropUnsafeLinks } from "./links.js";

test("safeHref: http(s) and the page's places only", () => {
  for (const ok of ["https://typst.app", "http://a.org/x", "HTTPS://A.ORG", "#loc-1"]) assert.ok(safeHref(ok), ok);
  for (const bad of ["javascript:alert(1)", " JavaScript:alert(1)", "data:text/html,x", "vbscript:x", "mailto:a@b.c", "x"]) {
    assert.ok(!safeHref(bad), bad);
  }
});

// (an element as the page's DOM gives it, its attributes and its children)
const element = (attributes, children = []) => {
  const self = {
    attributes: Object.entries(attributes).map(([name, value]) => ({ name, localName: name.split(":").at(-1), value })),
    removeAttributeNode(a) { self.attributes = self.attributes.filter(b => b !== a); },
    querySelectorAll: () => children.flatMap(c => [c, ...c.querySelectorAll("*")]),
  };
  return self;
};

test("dropUnsafeLinks: Typst's two attributes of a javascript: link removed, an https one kept", () => {
  // (Typst's SVG: <a href="…" xlink:href="…">, both written as the code wrote the link)
  const bad = element({ href: "javascript:alert(1)", "xlink:href": "javascript:alert(1)", transform: "translate(1 2)" });
  const good = element({ href: "https://a.org", "xlink:href": "https://a.org" });
  const root = element({}, [element({}, [bad]), good]);
  assert.equal(dropUnsafeLinks(root), 2);
  assert.deepEqual(bad.attributes.map(a => a.name), ["transform"]);
  assert.deepEqual(good.attributes.map(a => a.name), ["href", "xlink:href"]);
});
