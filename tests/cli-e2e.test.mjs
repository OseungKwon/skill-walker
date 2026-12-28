import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { test } from "node:test";

const ROOT = path.resolve(import.meta.dirname, "..");
const WALKER = path.join(ROOT, "dist", "walker.mjs");

function runWalker(args, env = {}) {
  return spawnSync(process.execPath, [WALKER, ...args], {
    encoding: "utf-8",
    env: { ...process.env, ...env },
  });
}

function makeTmpDir(prefix = "sw-test-") {
  return fs.mkdtempSync(path.join(os.tmpdir(), prefix));
}

test("setup, init, list, status, prep, capture, contract, verify, view end-to-end", () => {
  const pkgVersion = JSON.parse(fs.readFileSync(path.join(ROOT, "package.json"), "utf-8")).version;
  const ver = runWalker(["--version"]);
  assert.equal(ver.status, 0, ver.stderr);
  assert.equal(ver.stdout.trim(), pkgVersion);

  const tmpHome = makeTmpDir();
  try {
    // 1. setup
    const setup = runWalker(["--home", tmpHome, "setup"]);
    assert.equal(setup.status, 0, setup.stderr);
    assert.ok(fs.existsSync(path.join(tmpHome, "walker.yaml")));

    // 2. init
    const init = runWalker([
      "--home", tmpHome,
      "init", "demo-skill",
      "--kind", "skill",
      "--description", "Demo skill for testing",
    ]);
    assert.equal(init.status, 0, init.stderr);
    const assetDir = path.join(tmpHome, "assets", "demo-skill");
    assert.ok(fs.existsSync(path.join(assetDir, "meta.yaml")));

    // 3. list & status
    const list = runWalker(["--home", tmpHome, "list"]);
    assert.equal(list.status, 0);
    assert.match(list.stdout, /demo-skill/);

    const status = runWalker(["--home", tmpHome, "status"]);
    assert.equal(status.status, 0);
    assert.match(status.stdout, /demo-skill/);

    // 4. capture (manual + heuristic from-trace)
    const cap = runWalker([
      "--home", tmpHome,
      "capture", "demo-skill",
      "--input", "format date 2026-12-27",
      "--expected", "2026/12/27",
      "--split", "dev",
    ]);
    assert.equal(cap.status, 0, cap.stderr);

    const traceFile = path.join(tmpHome, "fail.log");
    fs.writeFileSync(traceFile, "input: parse yaml\nerror: crashed on colon\n", "utf-8");
    const capTrace = runWalker([
      "--home", tmpHome,
      "capture", "demo-skill",
      "--from-trace", traceFile,
      "--split", "dev",
    ]);
    assert.equal(capTrace.status, 0, capTrace.stderr);

    // 5. prep removes placeholders when real cases exist
    const prep = runWalker(["--home", tmpHome, "prep", "demo-skill"]);
    assert.equal(prep.status, 0, prep.stderr);

    // 6. contract --init --force creates unapproved draft, contract check returns 2 until approved
    const cInit = runWalker(["--home", tmpHome, "contract", "demo-skill", "--init", "--force"]);
    assert.equal(cInit.status, 0, cInit.stderr);
    const reqPath = path.join(assetDir, "requirements.json");
    assert.ok(fs.existsSync(reqPath));
    const reqData = JSON.parse(fs.readFileSync(reqPath, "utf-8"));
    assert.equal(reqData.approved, false);

    const cCheckFail = runWalker(["--home", tmpHome, "contract", "demo-skill"]);
    assert.equal(cCheckFail.status, 2);

    // Approve contract & scaffold verification
    reqData.approved = true;
    reqData.approved_by = "test-human";
    fs.writeFileSync(reqPath, JSON.stringify(reqData, null, 2), "utf-8");

    const evFile = path.join(tmpHome, "sample-evidence.txt");
    fs.writeFileSync(evFile, "verified output", "utf-8");
    const verifyScaffold = runWalker([
      "--home", tmpHome,
      "verify", "demo-skill", "champion",
      "--evidence", evFile,
    ]);
    assert.equal(verifyScaffold.status, 2); // scaffold is UNVERIFIED
    assert.ok(fs.existsSync(path.join(assetDir, "verification", "champion.json")));

    // 7. view --print generates BRIEFING.md with Awake vs Asleep summary
    const view = runWalker(["--home", tmpHome, "view", "--print"]);
    assert.equal(view.status, 0, view.stderr);
    assert.match(view.stdout, /Awake vs Asleep/);
    assert.match(view.stdout, /Does it beat Bare/);
    assert.ok(fs.existsSync(path.join(tmpHome, "reports", "BRIEFING.md")));
  } finally {
    fs.rmSync(tmpHome, { recursive: true, force: true });
  }
});

test("discover detects EN/KO trigger collisions, duplicate drift, bloat, sleep states, and CI exit 2", () => {
  const tmpHome = makeTmpDir();
  const skillsDirA = path.join(tmpHome, "skills-a");
  const skillsDirB = path.join(tmpHome, "skills-b");
  fs.mkdirSync(path.join(skillsDirA, "ui-helper"), { recursive: true });
  fs.mkdirSync(path.join(skillsDirA, "frontend-guide"), { recursive: true });
  fs.mkdirSync(path.join(skillsDirA, "bloated-skill"), { recursive: true });
  fs.mkdirSync(path.join(skillsDirB, "ui-helper"), { recursive: true });

  fs.writeFileSync(
    path.join(skillsDirA, "ui-helper", "SKILL.md"),
    "---\nname: ui-helper\ndescription: Frontend UI design, layout, typography, and visual dashboard components\n---\n# ui-helper\n",
    "utf-8",
  );
  fs.writeFileSync(
    path.join(skillsDirA, "frontend-guide", "SKILL.md"),
    "---\nname: frontend-guide\ndescription: 프론트엔드 디자인 레이아웃 타이포그래피 시각 대시보드 컴포넌트 가이드\n---\n# frontend-guide\n",
    "utf-8",
  );
  fs.writeFileSync(
    path.join(skillsDirA, "bloated-skill", "SKILL.md"),
    "---\nname: bloated-skill\ndescription: Small focused helper\n---\n" + "line\n".repeat(260),
    "utf-8",
  );
  // Diverged duplicate copy in skillsDirB
  fs.writeFileSync(
    path.join(skillsDirB, "ui-helper", "SKILL.md"),
    "---\nname: ui-helper\ndescription: Outdated copy\n---\n# ui-helper v0\n",
    "utf-8",
  );

  try {
    const res = runWalker([
      "--home", tmpHome,
      "discover",
      "--path", skillsDirA,
      "--path", skillsDirB,
      "--ci",
      "--fail-on-bloat",
      "--json",
    ]);
    assert.equal(res.status, 2);
    const data = JSON.parse(res.stdout);
    assert.ok(data.collisions.length >= 1, "should detect EN/KO collision");
    assert.equal(data.collisions[0].severity, "high");
    assert.equal(data.duplicate_copies.length, 1);
    assert.equal(data.duplicate_copies[0].content_differs, true);
    assert.equal(data.bloated.length, 1);
    assert.equal(data.bloated[0].name, "bloated-skill");
    assert.equal(data.ci.passed, false);
    assert.ok(data.sleep_diagnosis);
    assert.ok(data.sleep_diagnosis.counts.friction >= 2);
    assert.ok(data.sleep_diagnosis.counts.heavy >= 1);
  } finally {
    fs.rmSync(tmpHome, { recursive: true, force: true });
  }
});

test("host-agent delegation mode creates job manifest without terminal CLI and accepts submit/finalize", () => {
  const tmpHome = makeTmpDir();
  try {
    runWalker(["--home", tmpHome, "setup"]);
    runWalker(["--home", tmpHome, "init", "host-test", "--kind", "skill"]);
    runWalker([
      "--home", tmpHome,
      "capture", "host-test",
      "--input", "say hello",
      "--expected", "hello",
      "--split", "holdout",
    ]);

    // Simulate Codex Desktop App environment with empty PATH (no CLI binary available)
    const arena = runWalker(
      ["--home", tmpHome, "arena", "host-test", "--split", "holdout", "--backend", "host"],
      { CODEX_APP: "1" },
    );
    assert.equal(arena.status, 0, arena.stderr);
    assert.match(arena.stdout, /\[host-mode\] Created host-agent evaluation job:/);

    const m = /Created host-agent evaluation job:\s*(\S+)/.exec(arena.stdout);
    assert.ok(m, "job id should be printed");
    const jobId = m[1];

    const list = runWalker(["--home", tmpHome, "job", "list"]);
    assert.equal(list.status, 0);
    assert.match(list.stdout, new RegExp(jobId));

    const show = runWalker(["--home", tmpHome, "job", "show", jobId]);
    assert.equal(show.status, 0);
    const job = JSON.parse(show.stdout);
    assert.ok(job.items.length >= 2);

    // Finalize before submitting should fail with exit 2
    const earlyFin = runWalker(["--home", tmpHome, "job", "finalize", jobId]);
    assert.equal(earlyFin.status, 2);

    // Submit all items with explicit scores
    for (const item of job.items) {
      const sub = runWalker([
        "--home", tmpHome,
        "job", "submit", jobId,
        "--item", item.item_id,
        "--output", "hello",
        "--score", item.candidate === "champion" ? "90" : "70",
        "--pass", "true",
      ]);
      assert.equal(sub.status, 0, sub.stderr);
    }

    const fin = runWalker(["--home", tmpHome, "job", "finalize", jobId]);
    assert.equal(fin.status, 0, fin.stderr);
    assert.match(fin.stdout, /Finalized host job/);
    const reportPath = path.join(tmpHome, "reports", "host-test-holdout-host-result.json");
    assert.ok(fs.existsSync(reportPath), "finalize should write Arena host result JSON");
    const saved = JSON.parse(fs.readFileSync(reportPath, "utf-8"));
    assert.equal(saved.engine, "host");
    assert.equal(saved.bare_delta, 20);

    // Host evolve job -> submit -> finalize writes challenger_a bundle
    const ev = runWalker(["--home", tmpHome, "evolve", "host-test", "--tracks", "a", "--backend", "host"]);
    assert.equal(ev.status, 0, ev.stderr);
    const em = /Created host-agent evolve job:\s*(\S+)/.exec(ev.stdout);
    assert.ok(em, "evolve job id should be printed");
    const evSub = runWalker([
      "--home", tmpHome,
      "job", "submit", em[1],
      "--item", "challenger_a",
      "--output", JSON.stringify({ schema_version: 1, files: { "SKILL.md": "# host-test\nSlim v2\n" } }),
    ]);
    assert.equal(evSub.status, 0, evSub.stderr);
    const evFin = runWalker(["--home", tmpHome, "job", "finalize", em[1]]);
    assert.equal(evFin.status, 0, evFin.stderr);
    assert.ok(fs.existsSync(path.join(tmpHome, "assets", "host-test", "candidates", "challenger_a", "SKILL.md")));

    // Host job submit-batch --file ... --finalize in a single command
    const arena2 = runWalker(["--home", tmpHome, "arena", "host-test", "--split", "holdout", "--backend", "host"]);
    assert.equal(arena2.status, 0, arena2.stderr);
    const m2 = /Created host-agent evaluation job:\s*(\S+)/.exec(arena2.stdout);
    assert.ok(m2);
    const job2 = JSON.parse(runWalker(["--home", tmpHome, "job", "show", m2[1]]).stdout);
    const batchFile = path.join(tmpHome, "batch-results.json");
    fs.writeFileSync(
      batchFile,
      JSON.stringify(
        job2.items.map((item) => ({
          item_id: item.item_id,
          output: "hello",
          score: item.candidate === "champion" ? 95 : 80,
          pass: true,
          reason: "batch ok",
        })),
      ),
      "utf-8",
    );
    const batchRes = runWalker(["--home", tmpHome, "job", "submit-batch", m2[1], "--file", batchFile, "--finalize"]);
    assert.equal(batchRes.status, 0, batchRes.stderr);
    assert.match(batchRes.stdout, /Submitted \d+ item\(s\) in batch/);
    assert.match(batchRes.stdout, /Finalized host job/);
    const saved2 = JSON.parse(fs.readFileSync(reportPath, "utf-8"));
    assert.equal(saved2.bare_delta, 15);
  } finally {
    fs.rmSync(tmpHome, { recursive: true, force: true });
  }
});

test("promote blocks --apply without valid holdout Arena report and previews diff safely", () => {
  const tmpHome = makeTmpDir();
  try {
    runWalker(["--home", tmpHome, "setup"]);
    runWalker(["--home", tmpHome, "init", "promo-test", "--kind", "skill"]);
    const candDir = path.join(tmpHome, "assets", "promo-test", "candidates");
    fs.mkdirSync(candDir, { recursive: true });
    fs.writeFileSync(path.join(candDir, "challenger_a.md"), "# promo-test\nLean v2\n", "utf-8");

    const preview = runWalker(["--home", tmpHome, "promote", "promo-test", "challenger_a"]);
    assert.equal(preview.status, 0, preview.stderr);
    assert.match(preview.stdout, /\[preview\] No files were modified/);

    const blocked = runWalker(["--home", tmpHome, "promote", "promo-test", "challenger_a", "--apply"]);
    assert.equal(blocked.status, 2);
    assert.match(blocked.stderr, /Promotion denied/);
  } finally {
    fs.rmSync(tmpHome, { recursive: true, force: true });
  }
});

test("install and uninstall manage Antigravity, Claude Code, and Codex targets cleanly", () => {
  const fakeHome = makeTmpDir("sw-install-home-");
  try {
    fs.mkdirSync(path.join(fakeHome, ".gemini", "antigravity"), { recursive: true });
    fs.mkdirSync(path.join(fakeHome, ".claude"), { recursive: true });
    fs.mkdirSync(path.join(fakeHome, ".codex"), { recursive: true });
    fs.mkdirSync(path.join(fakeHome, ".agents", "skills", "skill-walker"), { recursive: true });

    const inst = runWalker(["install", "--clean-duplicates"], { HOME: fakeHome });
    assert.equal(inst.status, 0, inst.stderr);
    assert.ok(fs.existsSync(path.join(fakeHome, ".gemini", "config", "plugins", "skill-walker", "plugin.json")));
    assert.ok(fs.existsSync(path.join(fakeHome, ".gemini", "config", "plugins", "skill-walker", "skills", "skill-walker", "SKILL.md")));
    assert.ok(fs.existsSync(path.join(fakeHome, ".claude", "skills", "skill-walker", "SKILL.md")));
    assert.ok(fs.existsSync(path.join(fakeHome, ".codex", "skills", "skill-walker", "SKILL.md")));
    assert.equal(fs.existsSync(path.join(fakeHome, ".agents", "skills", "skill-walker")), false);

    const uninst = runWalker(["uninstall"], { HOME: fakeHome });
    assert.equal(uninst.status, 0, uninst.stderr);
    assert.equal(fs.existsSync(path.join(fakeHome, ".gemini", "config", "plugins", "skill-walker")), false);
    assert.equal(fs.existsSync(path.join(fakeHome, ".claude", "skills", "skill-walker")), false);
    assert.equal(fs.existsSync(path.join(fakeHome, ".codex", "skills", "skill-walker")), false);

    // --link mode creates symlinks directly to the repo's synced bundles
    const linked = runWalker(["install", "--link"], { HOME: fakeHome });
    assert.equal(linked.status, 0, linked.stderr);
    assert.ok(fs.lstatSync(path.join(fakeHome, ".gemini", "config", "plugins", "skill-walker")).isSymbolicLink());
    assert.ok(fs.lstatSync(path.join(fakeHome, ".claude", "skills", "skill-walker")).isSymbolicLink());
    assert.ok(fs.lstatSync(path.join(fakeHome, ".codex", "skills", "skill-walker")).isSymbolicLink());
  } finally {
    fs.rmSync(fakeHome, { recursive: true, force: true });
  }
});

test("no-arg CLI runs instant discover scan and --help tiers core vs --all commands", () => {
  const fakeHome = makeTmpDir("sw-noarg-");
  try {
    const helpCore = runWalker(["--help"]);
    assert.equal(helpCore.status, 0, helpCore.stderr);
    assert.match(helpCore.stdout, /Core commands:/);
    assert.match(helpCore.stdout, /--help --all/);
    assert.doesNotMatch(helpCore.stdout, /Advanced \/ pipeline commands:/);

    const helpAll = runWalker(["--help", "--all"]);
    assert.equal(helpAll.status, 0, helpAll.stderr);
    assert.match(helpAll.stdout, /Advanced \/ pipeline commands:/);
    assert.match(helpAll.stdout, /\barena\b/);

    // Running with no command executes discover immediately without failing
    const noArg = runWalker(["--home", fakeHome], { HOME: fakeHome });
    assert.equal(noArg.status, 0, noArg.stderr);
    assert.match(noArg.stdout, /skill-walker — don't sleep\. use skill-walker\./);
    assert.match(noArg.stdout, /Next:/);
  } finally {
    fs.rmSync(fakeHome, { recursive: true, force: true });
  }
});

test("prep syncs stub SKILL.md from meta.yaml source_path and warns on small sample", () => {
  const tmpHome = makeTmpDir("sw-prep-source-");
  const liveDir = path.join(tmpHome, "external-skill");
  fs.mkdirSync(liveDir, { recursive: true });
  const liveFile = path.join(liveDir, "SKILL.md");
  const liveBody = "---\nname: ext-skill\ndescription: External skill\n---\n\n" + "Detailed guideline line.\n".repeat(40);
  fs.writeFileSync(liveFile, liveBody, "utf-8");

  try {
    runWalker(["--home", tmpHome, "setup"]);
    runWalker(["--home", tmpHome, "init", "ext-skill", "--kind", "skill", "--description", "External skill"]);
    const assetDir = path.join(tmpHome, "assets", "ext-skill");
    const metaPath = path.join(assetDir, "meta.yaml");
    const metaRaw = fs.readFileSync(metaPath, "utf-8");
    fs.writeFileSync(metaPath, metaRaw.replace(/source_path:.*/, `source_path: "${liveFile}"`), "utf-8");
    runWalker(["--home", tmpHome, "capture", "ext-skill", "--input", "case 1", "--expected", "ok", "--split", "dev"]);

    const prep = runWalker(["--home", tmpHome, "prep", "ext-skill"]);
    assert.equal(prep.status, 0, prep.stderr);
    assert.match(prep.stdout, /synced stub asset body from live skill file/);
    assert.match(prep.stdout, /small sample/);
    assert.match(prep.stdout, /Recommended eval case counts \(complexity:/);
    assert.match(prep.stdout, /\(recommended\): dev \d+ \/ holdout \d+/);
    const syncedBody = fs.readFileSync(path.join(assetDir, "SKILL.md"), "utf-8");
    assert.equal(syncedBody, liveBody);
  } finally {
    fs.rmSync(tmpHome, { recursive: true, force: true });
  }
});
