import { build } from "esbuild";
import { copyFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
const require = createRequire(import.meta.url);
const font = dirname(
  require.resolve("@fontsource-variable/inter/package.json"),
);
copyFileSync(
  join(font, "files/inter-latin-wght-normal.woff2"),
  "dist/inter.woff2",
);
copyFileSync(join(font, "LICENSE"), "dist/inter.LICENSE.txt");
copyFileSync("ui/index.html", "dist/index.html");
copyFileSync("ui/qwen-worker.mjs", "dist/qwen-worker.mjs");
await build({
  entryPoints: ["ui/app.jsx"],
  bundle: true,
  minify: true,
  legalComments: "external",
  outfile: "dist/app.js",
  external: ["./inter.woff2"],
  define: { "process.env.NODE_ENV": '"production"' },
});
