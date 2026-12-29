import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { test } from "node:test";
import { pathToFileURL } from "node:url";
import { buildSync } from "esbuild";

const ROOT = path.resolve(import.meta.dirname, "..");
const WALKER = path.join(ROOT, "dist", "walker.mjs");

function makeTmpDir(prefix = "sw-inv-test-") {
  return fs.mkdtempSync(path.join(os.tmpdir(), prefix));
}

function runWalker(args) {
  return spawnSync(process.execPath, [WALKER, ...args], { encoding: "utf-8" });
}

async function loadCoreModules() {
  const tmpDir = makeTmpDir("sw-inv-mod-");
  const outInv = path.join(tmpDir, "inventory.mjs");
  const outCon = path.join(tmpDir, "contracts.mjs");
  const banner = { js: 'import { createRequire as __cr } from "node:module"; const require = __cr(import.meta.url);' };
  buildSync({
    entryPoints: [path.join(ROOT, "src/core/inventory.ts")],
    bundle: true,
    platform: "node",
    format: "esm",
    target: "node22",
    banner,
    outfile: outInv,
  });
  buildSync({
    entryPoints: [path.join(ROOT, "src/core/contracts.ts")],
    bundle: true,
    platform: "node",
    format: "esm",
    target: "node22",
    banner,
    outfile: outCon,
  });
  const inv = await import(pathToFileURL(outInv).href);
  const con = await import(pathToFileURL(outCon).href);
  return { inv, con, cleanup: () => fs.rmSync(tmpDir, { recursive: true, force: true }) };
}

test("checkPreservation blocks unjustified drops and missing references/ pointers, allows pointed bundles and approved_drops", async () => {
  const { inv, cleanup } = await loadCoreModules();
  const dir = makeTmpDir();
  try {
    const champDir = path.join(dir, "champion");
    fs.mkdirSync(path.join(champDir, "references"), { recursive: true });
    const champEntry = path.join(champDir, "SKILL.md");
    fs.writeFileSync(
      champEntry,
      [
        "---",
        "name: ext-helper",
        "description: Build Chrome MV3 extensions and publish to Chrome Web Store.",
        "---",
        "# ext-helper",
        "",
        "## Side Panel API",
        "Use `chrome.sidePanel` and `setPanelBehavior({ openPanelOnActionIconClick: true })`.",
        "",
        "## User Scripts",
        "Register isolated scripts with `chrome.userScripts` API and check runtime permissions.",
        "",
      ].join("\n"),
      "utf-8",
    );
    fs.writeFileSync(
      path.join(champDir, "references", "webstore.md"),
      "# Chrome Web Store Publishing\nHandle privacy policy and review rejections for `declarativeNetRequest`.\n",
      "utf-8",
    );

    const inventory = inv.extractInventory(champEntry);
    assert.ok(inventory.items.some((i) => i.id.startsWith("sec-side-panel")));
    assert.ok(inventory.items.some((i) => i.id.startsWith("sec-user-scripts")));
    assert.ok(inventory.items.some((i) => i.id === "ref-webstore"));

    // 1. Lean single file drops userScripts and webstore.md -> BLOCKED
    const leanPath = path.join(dir, "lean.md");
    fs.writeFileSync(
      leanPath,
      "# ext-helper\nUse `chrome.sidePanel` and `setPanelBehavior` for MV3 Chrome extensions.\n",
      "utf-8",
    );
    const leanRes = inv.checkPreservation(inventory, leanPath);
    assert.equal(leanRes.ok, false);
    assert.ok(leanRes.unjustified_drops.some((i) => i.id.startsWith("sec-user-scripts")));
    assert.ok(leanRes.unjustified_drops.some((i) => i.id === "ref-webstore"));

    // 2. Bundle moves webstore.md and user-scripts.md WITHOUT SKILL.md pointers -> BLOCKED (missing pointer)
    const noPtrDir = path.join(dir, "cand-no-ptr");
    fs.mkdirSync(path.join(noPtrDir, "references"), { recursive: true });
    const noPtrEntry = path.join(noPtrDir, "SKILL.md");
    fs.writeFileSync(
      noPtrEntry,
      "# ext-helper\nBuild Chrome MV3 extensions and publish to Chrome Web Store.\nUse `chrome.sidePanel` and `setPanelBehavior`.\n",
      "utf-8",
    );
    fs.writeFileSync(
      path.join(noPtrDir, "references", "webstore.md"),
      "# Chrome Web Store Publishing\nHandle privacy policy and review rejections.\n",
      "utf-8",
    );
    fs.writeFileSync(
      path.join(noPtrDir, "references", "user-scripts.md"),
      "## User Scripts\nRegister isolated scripts with `chrome.userScripts` API and check runtime permissions.\n",
      "utf-8",
    );
    const noPtrRes = inv.checkPreservation(inventory, noPtrEntry);
    assert.equal(noPtrRes.ok, false);
    assert.ok(noPtrRes.missing_pointers.length >= 2);

    // 3. Bundle WITH SKILL.md pointers -> PASS (100% preserved)
    const ptrDir = path.join(dir, "cand-ptr");
    fs.mkdirSync(path.join(ptrDir, "references"), { recursive: true });
    const ptrEntry = path.join(ptrDir, "SKILL.md");
    fs.writeFileSync(
      ptrEntry,
      [
        "# ext-helper",
        "Build Chrome MV3 extensions and publish to Chrome Web Store.",
        "Use `chrome.sidePanel` and `setPanelBehavior`.",
        "Read `references/user-scripts.md` when using `userScripts`.",
        "Read `references/webstore.md` for Web Store publishing and review rejections.",
      ].join("\n"),
      "utf-8",
    );
    fs.writeFileSync(
      path.join(ptrDir, "references", "webstore.md"),
      "# Chrome Web Store Publishing\nHandle privacy policy and review rejections.\n",
      "utf-8",
    );
    fs.writeFileSync(
      path.join(ptrDir, "references", "user-scripts.md"),
      "## User Scripts\nRegister isolated scripts with `chrome.userScripts` API and check runtime permissions.\n",
      "utf-8",
    );
    const ptrRes = inv.checkPreservation(inventory, ptrEntry);
    assert.equal(ptrRes.ok, true, JSON.stringify(ptrRes.unjustified_drops, null, 2));
    assert.ok(ptrRes.counts.moved_to_reference >= 1);
    assert.equal(ptrRes.preserved, ptrRes.total);

    // 4. approved_drops explicitly waives removed capability
    const userScriptsId = inventory.items.find((i) => i.id.startsWith("sec-user-scripts")).id;
    const webstoreId = inventory.items.find((i) => i.id === "ref-webstore").id;
    const approvedRes = inv.checkPreservation(inventory, leanPath, [userScriptsId, webstoreId]);
    assert.equal(approvedRes.counts.approved_drop, 2);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
    cleanup();
  }
});

test("promotionGate enforces preservation, coverage, zero case-level regressions, and lossless diet", async () => {
  const { inv, con, cleanup } = await loadCoreModules();
  try {
    const details = [
      { case_id: "c1", candidate: "champion", score: 100, pass: true },
      { case_id: "c2", candidate: "champion", score: 60, pass: false },
      { case_id: "c1", candidate: "challenger_a", score: 50, pass: false },
      { case_id: "c2", candidate: "challenger_a", score: 100, pass: true },
    ];
    const regs = inv.findCaseRegressions(details, "challenger_a");
    assert.equal(regs.length, 1);
    assert.equal(regs[0].case_id, "c1");

    // Regression blocks promotion even if avg_score increased (75 -> 80)
    const regGate = con.promotionGate(
      { status: "PASS", reasons: [] },
      { total: 2, passed: 2, errors: 0, avg_score: 80, prompt_chars: 1000, avg_latency: 1.0, budget_verified: true, budget_limits: {} },
      { total: 2, passed: 1, errors: 0, avg_score: 75, prompt_chars: 2000, avg_latency: 1.0, budget_verified: true, budget_limits: {} },
      "holdout",
      {
        preservation: { ok: true, total: 2, preserved: 2, dropped: 0, counts: { kept_in_skill: 2, moved_to_reference: 0, moved_to_script: 0, approved_drop: 0, dropped_unjustified: 0 }, items: [], unjustified_drops: [], missing_pointers: [] },
        coverage: { ok: true, total: 2, covered: 2, uncovered: 0, uncovered_ids: [], uncovered_items: [], items: [] },
        regressions: regs,
      },
    );
    assert.equal(regGate.eligible, false);
    assert.equal(regGate.verdict, "BLOCKED");
    assert.ok(regGate.reasons.some((r) => r.includes("Regression on case c1")));

    // Lossless diet (same pass rate, 0 regressions, 100% preservation, 100% coverage, >=30% smaller SKILL.md) -> SAFE_TO_REPLACE
    const okGate = con.promotionGate(
      { status: "PASS", reasons: [] },
      { total: 2, passed: 2, errors: 0, avg_score: 95, prompt_chars: 1000, avg_latency: 1.0, budget_verified: true, budget_limits: {} },
      { total: 2, passed: 2, errors: 0, avg_score: 95, prompt_chars: 2000, avg_latency: 1.0, budget_verified: true, budget_limits: {} },
      "holdout",
      {
        preservation: { ok: true, total: 2, preserved: 2, dropped: 0, counts: { kept_in_skill: 1, moved_to_reference: 1, moved_to_script: 0, approved_drop: 0, dropped_unjustified: 0 }, items: [], unjustified_drops: [], missing_pointers: [] },
        coverage: { ok: true, total: 2, covered: 2, uncovered: 0, uncovered_ids: [], uncovered_items: [], items: [] },
        regressions: [],
      },
    );
    assert.equal(okGate.eligible, true);
    assert.equal(okGate.verdict, "SAFE_TO_REPLACE");
  } finally {
    cleanup();
  }
});

test("prep generates inventory.json with coverage gaps and promote previews BLOCKED verdict", () => {
  const tmpHome = makeTmpDir();
  try {
    runWalker(["--home", tmpHome, "setup"]);
    runWalker(["--home", tmpHome, "init", "gate-demo", "--kind", "skill"]);
    const assetDir = path.join(tmpHome, "assets", "gate-demo");
    fs.writeFileSync(
      path.join(assetDir, "SKILL.md"),
      [
        "---",
        "name: gate-demo",
        "description: Demo skill with two distinct capabilities.",
        "---",
        "# gate-demo",
        "",
        "## Side Panel Setup",
        "Configure `chrome.sidePanel` with `openPanelOnActionIconClick`.",
        "",
        "## Store Publishing",
        "Prepare privacy policy and respond to Chrome Web Store review rejections.",
        "",
      ].join("\n"),
      "utf-8",
    );
    runWalker([
      "--home", tmpHome,
      "capture", "gate-demo",
      "--input", "Configure chrome.sidePanel action click",
      "--expected", "Use openPanelOnActionIconClick",
      "--split", "dev",
    ]);

    const prep = runWalker(["--home", tmpHome, "prep", "gate-demo"]);
    assert.equal(prep.status, 0, prep.stderr);
    assert.match(prep.stdout, /inventory: .* capability\(ies\) indexed/);
    assert.match(prep.stdout, /coverage gap:/);
    assert.match(prep.stdout, /약 \d+(?:\.\d+)?~\d+(?:\.\d+)?분/);
    assert.ok(fs.existsSync(path.join(assetDir, "inventory.json")));

    const autoDry = runWalker(["--home", tmpHome, "auto", "gate-demo", "--dry-run"]);
    assert.equal(autoDry.status, 0, autoDry.stderr);
    assert.match(autoDry.stdout, /Estimated time: 약 /);

    const candDir = path.join(assetDir, "candidates");
    fs.mkdirSync(candDir, { recursive: true });
    fs.writeFileSync(
      path.join(candDir, "challenger_a.md"),
      "# gate-demo\nConfigure `chrome.sidePanel` only.\n",
      "utf-8",
    );

    const promo = runWalker(["--home", tmpHome, "promote", "gate-demo", "challenger_a"]);
    assert.equal(promo.status, 0, promo.stderr);
    assert.match(promo.stdout, /안전 점검/);
    assert.match(promo.stdout, /\[기능 누락\] Store Publishing/);
    assert.match(promo.stdout, /판정\s+: 교체 보류/);

    // Broken bundled script must be caught and blocked immediately (0 LLM calls)
    const badPkgDir = path.join(candDir, "challenger_b");
    fs.mkdirSync(path.join(badPkgDir, "scripts"), { recursive: true });
    fs.writeFileSync(
      path.join(badPkgDir, "SKILL.md"),
      "# gate-demo\n## Side Panel Setup\nConfigure `chrome.sidePanel` with `openPanelOnActionIconClick`.\n## Store Publishing\nPrepare privacy policy and respond to Chrome Web Store review rejections.\nRun `scripts/bad.mjs`.\n",
      "utf-8",
    );
    fs.writeFileSync(path.join(badPkgDir, "scripts", "bad.mjs"), "const broken = (;\n", "utf-8");
    const promoBadScript = runWalker(["--home", tmpHome, "promote", "gate-demo", "challenger_b"]);
    assert.equal(promoBadScript.status, 0, promoBadScript.stderr);
    assert.match(promoBadScript.stdout, /\[스크립트 오류\] scripts\/bad\.mjs/);
    assert.match(promoBadScript.stdout, /판정\s+: 교체 보류/);
  } finally {
    fs.rmSync(tmpHome, { recursive: true, force: true });
  }
});

test("evolve injects dev benchmark failure diagnostics and lossless inventory rules for both Track A and B without leaking holdout", () => {
  const tmpHome = makeTmpDir();
  try {
    runWalker(["--home", tmpHome, "setup"]);
    runWalker(["--home", tmpHome, "init", "improve-demo", "--kind", "skill"]);
    const assetDir = path.join(tmpHome, "assets", "improve-demo");
    fs.writeFileSync(
      path.join(assetDir, "SKILL.md"),
      [
        "---",
        "name: improve-demo",
        "description: Improve demo skill with two capabilities.",
        "---",
        "# improve-demo",
        "",
        "## Side Panel API",
        "Use `chrome.sidePanel`.",
        "",
        "## Store Publishing",
        "Write privacy policy for Chrome Web Store.",
        "",
      ].join("\n"),
      "utf-8",
    );
    fs.writeFileSync(
      path.join(assetDir, "evals", "holdout.yaml"),
      "- id: holdout-secret\n  input: TOP_SECRET_HOLDOUT_TOKEN\n  expected: never leak this\n",
      "utf-8",
    );
    runWalker(["--home", tmpHome, "prep", "improve-demo"]);

    // Save a dev baseline report with 1 failing case
    fs.mkdirSync(path.join(tmpHome, "reports"), { recursive: true });
    fs.writeFileSync(
      path.join(tmpHome, "reports", "improve-demo-dev-codex-result.json"),
      JSON.stringify(
        {
          asset: "improve-demo",
          split: "dev",
          summaries: [{ id: "champion", avg_score: 60, passed: 1, total: 2 }],
          details: [
            { case_id: "dev-001", candidate: "champion", score: 100, pass: true, reason: "ok" },
            {
              case_id: "dev-002",
              candidate: "champion",
              score: 20,
              pass: false,
              reason: "Used wrong property openPanelOnActionIconClick",
            },
          ],
        },
        null,
        2,
      ),
      "utf-8",
    );

    // Save a radar pattern card
    fs.mkdirSync(path.join(tmpHome, "radar", "patterns"), { recursive: true });
    fs.writeFileSync(
      path.join(tmpHome, "radar", "patterns", "2026-12-29.md"),
      "# Radar\nKeep deterministic regex validation inside scripts/.\n",
      "utf-8",
    );

    const ev = runWalker(["--home", tmpHome, "evolve", "improve-demo", "--tracks", "a,b", "--backend", "host"]);
    assert.equal(ev.status, 0, ev.stderr);
    const m = /Created host-agent evolve job:\s*(\S+)/.exec(ev.stdout);
    assert.ok(m, "evolve job id should be printed");
    const show = runWalker(["--home", tmpHome, "job", "show", m[1]]);
    assert.equal(show.status, 0, show.stderr);
    const job = JSON.parse(show.stdout);
    assert.equal(job.items.length, 2);

    for (const item of job.items) {
      assert.match(item.prompt, /Placement Rubric/);
      assert.match(item.prompt, /Latest AI Pattern Card/);
      assert.match(item.prompt, /Keep deterministic regex validation inside scripts/);
      assert.match(item.prompt, /Dev Benchmark Failure Diagnostics/);
      assert.match(item.prompt, /dev-002/);
      assert.match(item.prompt, /openPanelOnActionIconClick/);
      assert.match(item.prompt, /Required Capability Inventory/);
      assert.match(item.prompt, /sec-side-panel-api/);
      assert.match(item.prompt, /sec-store-publishing/);
      assert.match(item.prompt, /references\/<name>\.md/);
      assert.match(item.prompt, /change_plan/);
      assert.doesNotMatch(item.prompt, /TOP_SECRET_HOLDOUT_TOKEN/);
    }

    // Submit a bundle with change_plan, finalize, and verify rationale appears in promote preview
    const bundlePayload = JSON.stringify({
      schema_version: 1,
      files: {
        "SKILL.md": "# improve-demo\n\n## Side Panel API\nUse `chrome.sidePanel` with `openPanelOnActionClick`.\n\n## Store Publishing\nWrite privacy policy for Chrome Web Store.\n",
      },
      change_plan: [
        { source: "dev_failure", ref: "dev-002", change: "Fixed property spelling to openPanelOnActionClick", expected_effect: "Passes side panel check" },
        { source: "radar", ref: "P-05", change: "Kept lean core rules in SKILL.md", expected_effect: "Lower context usage" },
      ],
    });
    for (const item of job.items) {
      const sub = runWalker(["--home", tmpHome, "job", "submit", m[1], "--item", item.item_id, "--output", bundlePayload]);
      assert.equal(sub.status, 0, sub.stderr);
    }
    const fin = runWalker(["--home", tmpHome, "job", "finalize", m[1]]);
    assert.equal(fin.status, 0, fin.stderr);
    assert.ok(fs.existsSync(path.join(assetDir, "candidates", "challenger_a.rationale.json")));

    const promo = runWalker(["--home", tmpHome, "promote", "improve-demo", "challenger_a"]);
    assert.equal(promo.status, 0, promo.stderr);
    assert.match(promo.stdout, /변경 근거:/);
    assert.match(promo.stdout, /\[실패 보완\]/);
    assert.match(promo.stdout, /\[최신 기법\]/);
  } finally {
    fs.rmSync(tmpHome, { recursive: true, force: true });
  }
});
