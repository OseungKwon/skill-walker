import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { test } from "node:test";
import { verifyCommitCase } from "../benchmarks/verifiers/verify-commit.mjs";
import { verifyMv3Case } from "../benchmarks/verifiers/verify-mv3.mjs";

const ROOT = path.resolve(import.meta.dirname, "..");

test("verify-mv3 catches objective MV3 mistakes and passes compliant answers", () => {
  const ds = JSON.parse(fs.readFileSync(path.join(ROOT, "benchmarks/datasets/chrome-extensions.json"), "utf-8"));
  assert.equal(ds.length, 21);

  const sidePanelCase = ds.find((c) => c.id === "mv3-02-side-panel-open");
  const badSidePanel = "```json\n{\"manifest_version\":3,\"side_panel\":{\"default_path\":\"p.html\"}}\n```\nchrome.sidePanel.setPanelBehavior({ openPanelOnActionIconClick: true }).then(() => {});";
  const badRes = verifyMv3Case(sidePanelCase, badSidePanel);
  assert.equal(badRes.pass, false);
  assert.equal(badRes.checks.find((c) => c.id === "side_panel_prop_exact").passed, false);
  assert.equal(badRes.checks.find((c) => c.id === "async_await_no_then").passed, false);

  const goodSidePanel = "manifest.json에 `\"action\": {}`를 두고 `default_popup`은 함께 쓰면 안 됩니다.\n```js\nawait chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true });\n```";
  const goodRes = verifyMv3Case(sidePanelCase, goodSidePanel);
  assert.equal(goodRes.pass, true);
});

test("verify-commit enforces 8-type whitelist, no scope, no trailer, no backticks, and plain style", () => {
  const ds = JSON.parse(fs.readFileSync(path.join(ROOT, "benchmarks/datasets/commit-message.json"), "utf-8"));
  assert.equal(ds.length, 15);

  const ciCase = ds.find((c) => c.id === "cm-01-ci-type-and-trailer");
  const badCi = "```\nbuild(ci): Node 22 캐시 추가.\n\nCo-Authored-By: AI <ai@example.com>\n```";
  const badRes = verifyCommitCase(ciCase, badCi);
  assert.equal(badRes.pass, false);
  assert.equal(badRes.checks.find((c) => c.id === "allowed_type_only").passed, false);
  assert.equal(badRes.checks.find((c) => c.id === "no_scope").passed, false);
  assert.equal(badRes.checks.find((c) => c.id === "no_trailer").passed, false);
  assert.equal(badRes.checks.find((c) => c.id === "no_trailing_period").passed, false);

  const goodCi = "```\nchore: CI 워크플로에 Node 22 캐시 추가\n```";
  const goodRes = verifyCommitCase(ciCase, goodCi);
  assert.equal(goodRes.pass, true);

  const retryCase = ds.find((c) => c.id === "cm-05-why-not-comment-copy");
  const badRetry = "```\nfix: 재시도 축소\n\n`retryCount`를 줄였습니다.\n```";
  const retryRes = verifyCommitCase(retryCase, badRetry);
  assert.equal(retryRes.pass, false);
  assert.equal(retryRes.checks.find((c) => c.id === "no_backticks_in_commit").passed, false);
  assert.equal(retryRes.checks.find((c) => c.id === "plain_korean_body").passed, false);
});
