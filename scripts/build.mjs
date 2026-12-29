import { build } from "esbuild";
import { chmodSync, copyFileSync, cpSync, existsSync, mkdirSync, readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const pkg = JSON.parse(readFileSync(resolve(root, "package.json"), "utf8"));
const outFile = resolve(root, "dist/walker.mjs");
const skillDir = resolve(root, "assets/skill-walker");
const skillOutFile = resolve(skillDir, "scripts/walker.mjs");
const pluginSkillDir = resolve(root, "plugins/antigravity/skills/skill-walker");

mkdirSync(dirname(outFile), { recursive: true });
mkdirSync(dirname(skillOutFile), { recursive: true });

await build({
  entryPoints: [resolve(root, "src/cli.ts")],
  outfile: outFile,
  bundle: true,
  platform: "node",
  format: "esm",
  target: "node22",
  define: {
    __WALKER_VERSION__: JSON.stringify(pkg.version),
  },
  banner: {
    js: '#!/usr/bin/env node\nimport { createRequire as __swCreateRequire } from "node:module";\nconst require = __swCreateRequire(import.meta.url);\n',
  },
  sourcemap: false,
  minify: true,
});

chmodSync(outFile, 0o755);
copyFileSync(outFile, skillOutFile);
chmodSync(skillOutFile, 0o755);

// Keep Antigravity plugin wrapper in sync with assets/skill-walker
mkdirSync(resolve(pluginSkillDir, "scripts"), { recursive: true });
copyFileSync(resolve(skillDir, "SKILL.md"), resolve(pluginSkillDir, "SKILL.md"));
copyFileSync(outFile, resolve(pluginSkillDir, "scripts/walker.mjs"));
chmodSync(resolve(pluginSkillDir, "scripts/walker.mjs"), 0o755);
if (existsSync(resolve(skillDir, "references"))) {
  cpSync(resolve(skillDir, "references"), resolve(pluginSkillDir, "references"), { recursive: true, force: true });
}
if (existsSync(resolve(skillDir, "templates"))) {
  cpSync(resolve(skillDir, "templates"), resolve(pluginSkillDir, "templates"), { recursive: true, force: true });
}

console.log(`Built ${outFile} (v${pkg.version}) and synced to skill & Antigravity plugin`);
