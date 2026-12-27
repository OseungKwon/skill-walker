import { build } from "esbuild";
import { chmodSync, copyFileSync, mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const outFile = resolve(root, "dist/walker.mjs");
const skillOutFile = resolve(root, "assets/skill-walker/scripts/walker.mjs");

mkdirSync(dirname(outFile), { recursive: true });
mkdirSync(dirname(skillOutFile), { recursive: true });

await build({
  entryPoints: [resolve(root, "src/cli.ts")],
  outfile: outFile,
  bundle: true,
  platform: "node",
  format: "esm",
  target: "node22",
  banner: {
    js: '#!/usr/bin/env node\nimport { createRequire as __swCreateRequire } from "node:module";\nconst require = __swCreateRequire(import.meta.url);\n',
  },
  sourcemap: false,
  minify: false,
});

chmodSync(outFile, 0o755);
copyFileSync(outFile, skillOutFile);
chmodSync(skillOutFile, 0o755);

console.log(`Built ${outFile} and synced to ${skillOutFile}`);
