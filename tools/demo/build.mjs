// The live demo's files, into dist/ (tools/docs.py site copies them as the site's demo/): its
// script bundled (demo.js and its packages, at package-lock.json's exact versions), typst.ts's
// WebAssembly as published, Libertinus (the maps' font) from typst-assets at a fixed tag, each
// checked by its sha256 (fonts.json), its licence beside it. Nothing then fetched from a server
// of another's by the page.
import { build } from "esbuild";
import { createHash } from "node:crypto";
import { existsSync } from "node:fs";
import { copyFile, mkdir, readFile, rm, writeFile } from "node:fs/promises";
import { basename, dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const dist = join(here, "dist");
await rm(dist, { recursive: true, force: true });
await mkdir(join(dist, "fonts"), { recursive: true });

await build({
  entryPoints: [join(here, "demo.js")],
  bundle: true,
  format: "esm",
  minify: true,
  target: "es2022",
  legalComments: "linked",
  outfile: join(dist, "demo.js"),
});

for (const [pkg, file] of [
  ["@myriaddreamin/typst-ts-web-compiler", "pkg/typst_ts_web_compiler_bg.wasm"],
  ["@myriaddreamin/typst-ts-renderer", "pkg/typst_ts_renderer_bg.wasm"],
]) {
  await copyFile(join(here, "node_modules", pkg, file), join(dist, basename(file)));
}

// The licences of what the script and the WebAssembly hold (package-lock.json's packages, each
// its own licence file), beside them
const lock = JSON.parse(await readFile(join(here, "package-lock.json"), "utf8"));
const notices = [];
for (const [path, info] of Object.entries(lock.packages)) {
  if (!path || info.dev) continue;
  const folder = join(here, path);
  const manifest = JSON.parse(await readFile(join(folder, "package.json"), "utf8"));
  const name = ["LICENSE", "LICENSE.md", "LICENSE.txt", "LICENCE"].find(n => existsSync(join(folder, n)));
  const text = name ? await readFile(join(folder, name), "utf8") : `(no licence file: ${manifest.license})`;
  notices.push(`${manifest.name} ${manifest.version} (${manifest.license})\n\n${text.trim()}\n`);
}
await writeFile(join(dist, "LICENSES.txt"), notices.join("\n" + "-".repeat(72) + "\n\n"));

const fonts = JSON.parse(await readFile(join(here, "fonts.json"), "utf8"));
for (const [path, sha256] of Object.entries(fonts.files)) {
  const response = await fetch(fonts.base + path);
  if (!response.ok) throw new Error(`${path}: ${response.status}`);
  const bytes = Buffer.from(await response.arrayBuffer());
  const found = createHash("sha256").update(bytes).digest("hex");
  if (found !== sha256) throw new Error(`${path}: sha256 ${found}, not ${sha256} (fonts.json)`);
  await writeFile(join(dist, "fonts", basename(path)), bytes);
}
console.log("tools/demo/dist: demo.js, the WebAssembly, the fonts");
