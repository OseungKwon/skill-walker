/**
 * Markdown operational briefing (BRIEFING.md), per-asset reports, and case-by-case improvement summary.
 */
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import {
  WALKER_CMD,
  isDir,
  isFile,
  iterAssets,
  loadJsonState,
  parseYamlMapping,
  paths,
} from "../core/workspace.js";
import { DEFAULT_USAGE_DAYS, analyzePortfolio, scanSkillUsage } from "../diagnosis/discover.js";
import { bareVerdict, classifyPortfolioSleep } from "../diagnosis/sleep-model.js";
import { discoverDirsFromConfig, loadBareDeltasForRegistered, registeredAssetMetas } from "../pipelines/assets.js";
import { findLatestHoldoutReport } from "../pipelines/promotion.js";

export function buildImprovementReport(
  name: string,
  report: Record<string, any>,
  candidateId: string,
): string {
  const summaries: Array<Record<string, any>> = report.summaries ?? [];
  const champ = summaries.find((s) => s.id === "champion");
  const bare = summaries.find((s) => s.id === "bare");
  const cand = summaries.find((s) => s.id === candidateId);
  if (!champ || !cand) return "";

  const scoreDelta = Number(cand.avg_score ?? 0) - Number(champ.avg_score ?? 0);
  const charsDeltaPct =
    champ.prompt_chars > 0 ? ((cand.prompt_chars - champ.prompt_chars) / champ.prompt_chars) * 100 : 0;
  const bv = bareVerdict(cand.avg_score, bare?.avg_score);

  const lines = [
    `# Improvement Summary: ${name} (${candidateId})`,
    "",
    `- **Takeaway**: Champion ${Number(champ.avg_score).toFixed(1)} -> ${candidateId} ${Number(cand.avg_score).toFixed(1)} (${scoreDelta >= 0 ? "+" : ""}${scoreDelta.toFixed(1)}) · 길이 ${charsDeltaPct >= 0 ? "+" : ""}${charsDeltaPct.toFixed(1)}% · **${bv.badge}**`,
    `- **Efficiency**: chars ${champ.prompt_chars} -> ${cand.prompt_chars}, latency ${Number(champ.avg_latency).toFixed(1)}s -> ${Number(cand.avg_latency).toFixed(1)}s`,
    "",
    "| Case | Champion | Candidate | Note |",
    "| --- | ---: | ---: | --- |",
  ];

  const details: Array<Record<string, any>> = report.details ?? [];
  const champCases = new Map<string, any>();
  const candCases = new Map<string, any>();
  for (const row of details) {
    if (row.candidate === "champion") champCases.set(String(row.case_id), row);
    if (row.candidate === candidateId) candCases.set(String(row.case_id), row);
  }
  for (const [cid, crow] of candCases.entries()) {
    const ch = champCases.get(cid);
    const before = ch ? `${Number(ch.score).toFixed(0)} (${ch.pass ? "PASS" : "FAIL"})` : "-";
    const after = `${Number(crow.score).toFixed(0)} (${crow.pass ? "PASS" : "FAIL"})`;
    lines.push(`| ${cid} | ${before} | ${after} | ${String(crow.reason ?? "").replace(/\|/g, "\\|")} |`);
  }

  const gate = (report.promotion_gates ?? {})[candidateId];
  if (gate) {
    lines.push("", `## Contract & Gate Status: \`${gate.status}\``);
    for (const r of gate.reasons ?? []) lines.push(`- ${r}`);
  }
  return lines.join("\n") + "\n";
}

export function cmdImprove(args: { name: string; candidate?: string; split?: string; cli?: string }): number {
  const split = args.split || "holdout";
  const prefix = `${args.name}-${split}-`;
  if (!isDir(paths.reportsDir)) {
    console.error(`Error: reports directory not found (${paths.reportsDir})`);
    return 1;
  }
  const matches = fs
    .readdirSync(paths.reportsDir)
    .filter((f) => f.startsWith(prefix) && f.endsWith("-result.json") && (!args.cli || f.includes(`-${args.cli}-`)))
    .map((f) => path.join(paths.reportsDir, f))
    .sort((a, b) => fs.statSync(b).mtimeMs - fs.statSync(a).mtimeMs);
  if (matches.length === 0) {
    console.error(`Error: no Arena result found for '${args.name}' (${split})`);
    return 1;
  }
  const rep = loadJsonState(matches[0]);
  const challengers = (rep.summaries ?? []).filter((s: any) => String(s.id ?? "").startsWith("challenger_"));
  const candId = args.candidate || String(challengers[0]?.id ?? "");
  if (!candId) {
    console.error("Error: no challenger candidate found in Arena report.");
    return 1;
  }
  const md = buildImprovementReport(args.name, rep, candId);
  const outPath = path.join(paths.reportsDir, `${args.name}-improvement.md`);
  fs.writeFileSync(outPath, md, "utf-8");
  console.log(md);
  console.log(`Saved: ${outPath}`);
  return 0;
}

export function generateBriefingMarkdown(): { briefingPath: string; content: string } {
  const cfg = isFile(paths.configPath) ? parseYamlMapping(paths.configPath) : {};
  const searchDirs = discoverDirsFromConfig(cfg);
  const portfolio = analyzePortfolio(searchDirs, registeredAssetMetas());
  const activeNames = (portfolio.skills ?? [])
    .filter((s: any) => s.status === "registered" || s.status === "unregistered")
    .map((s: any) => String(s.name));
  portfolio.usage = scanSkillUsage(activeNames, { days: Number(cfg.usage_days ?? DEFAULT_USAGE_DAYS) || DEFAULT_USAGE_DAYS });
  const bareDeltas = loadBareDeltasForRegistered();
  const sleep = classifyPortfolioSleep(portfolio, bareDeltas);

  const lines: string[] = [
    "# skill-walker Briefing",
    "",
    `> **don't sleep. use skill-walker.** — *Keep your evals. Delete your prompts.*`,
    `> Updated: ${new Date().toISOString().slice(0, 19).replace("T", " ")} UTC`,
    "",
    "## Savings & Health Summary (Awake vs Asleep)",
    "",
    `- **한눈에 보기**: ${sleep.headline}`,
    `- **상태 요약**: 🟢 잘 쓰는 중 ${sleep.counts.awake}개 (${sleep.awake_pct}%) · 🟡 너무 김 ${sleep.counts.heavy}개 · 😴 안 씀/효과 없음 ${sleep.counts.asleep}개 · 🔥 겹침/중복 ${sleep.counts.friction}개`,
    `- **AI가 매번 읽는 분량**: ~${Number(portfolio.summary?.total_desc_tokens ?? 0).toLocaleString()} 토큰 (정리 시 -${sleep.reclaimable_pct}% 가벼워짐)`,
    "",
    "## Action Items",
    "",
  ];

  if (sleep.priorities.length === 0) {
    lines.push("모든 스킬이 깔끔하게 잘 쓰이고 있어요. 지금 정리할 항목이 없습니다.");
  } else {
    lines.push("| # | 스킬 | 상태 | 이유 | 추천 행동 |");
    lines.push("| ---: | --- | --- | --- | --- |");
    sleep.priorities.forEach((item, idx) => {
      lines.push(
        `| ${idx + 1} | \`${item.name}\` | ${item.state} | ${item.reasons.join(" · ").replace(/\|/g, "\\|")} | ${item.action} |`,
      );
    });
  }

  lines.push("", "## Registered Assets (Does it beat Bare?)", "");
  const assets = iterAssets();
  if (assets.length === 0) {
    lines.push(`등록된 스킬이 없습니다. \`${WALKER_CMD} discover --register\`로 추가하세요.`);
  } else {
    lines.push("| 스킬 | 종류 | 스킬 없음 대비 효과 | 최근 리포트 |");
    lines.push("| --- | --- | --- | --- |");
    fs.mkdirSync(path.join(paths.reportsDir, "assets"), { recursive: true });
    for (const assetDir of assets) {
      const name = path.basename(assetDir);
      const meta = parseYamlMapping(path.join(assetDir, "meta.yaml"));
      const latest = findLatestHoldoutReport(name);
      const rep = latest ? loadJsonState(latest) : null;
      const champ = rep?.summaries?.find((s: any) => s.id === "champion");
      const bare = rep?.summaries?.find((s: any) => s.id === "bare");
      const cChars = Number(champ?.prompt_chars ?? 0);
      const totalCases = Number(champ?.total ?? 0);
      const isInvalidReport =
        Boolean(champ) && ((cChars > 0 && cChars < 400) || (totalCases > 0 && totalCases < 3));
      const bv = isInvalidReport
        ? {
            badge:
              cChars > 0 && cChars < 400
                ? "재비교 필요 (빈 원본으로 비교됨)"
                : `재비교 필요 (케이스 부족: ${totalCases}개)`,
            delta: null,
            state: "untested" as const,
          }
        : bareVerdict(champ?.avg_score, bare?.avg_score);
      const assetRel = `assets/${name}.md`;
      lines.push(`| [${name}](${assetRel}) | ${meta.kind ?? "skill"} | ${bv.badge} | ${latest ? path.basename(latest) : "-"} |`);

      const assetMd = [
        `# Asset Report: ${name}`,
        "",
        `- Kind: \`${meta.kind ?? "skill"}\``,
        `- Source: \`${meta.source_path ?? "-"}\``,
        `- **Bare Verdict**: ${bv.badge}`,
        "",
        rep
          ? `## Latest Holdout Arena (${rep.generated_at ?? ""})\n\n| Candidate | Avg Score | Passed | Chars |\n| --- | ---: | ---: | ---: |\n` +
            (rep.summaries ?? [])
              .map((s: any) => `| ${s.id} | ${Number(s.avg_score).toFixed(1)} | ${s.passed}/${s.total} | ${s.prompt_chars} |`)
              .join("\n")
          : "_No holdout Arena report yet._",
        "",
      ].join("\n");
      fs.writeFileSync(path.join(paths.reportsDir, assetRel), assetMd, "utf-8");
    }
  }

  fs.mkdirSync(paths.reportsDir, { recursive: true });
  const briefingPath = path.join(paths.reportsDir, "BRIEFING.md");
  const content = lines.join("\n") + "\n";
  fs.writeFileSync(briefingPath, content, "utf-8");
  return { briefingPath, content };
}

export function cmdView(args: { name?: string; output?: string; open?: boolean; printMd?: boolean }): number {
  const { briefingPath, content } = generateBriefingMarkdown();
  let targetPath = briefingPath;
  let outContent = content;

  if (args.name) {
    const assetPath = path.join(paths.reportsDir, "assets", `${args.name}.md`);
    if (!isFile(assetPath)) {
      console.error(`Error: report not found for '${args.name}'`);
      return 1;
    }
    targetPath = assetPath;
    outContent = fs.readFileSync(assetPath, "utf-8");
  }
  if (args.output) {
    fs.mkdirSync(path.dirname(args.output), { recursive: true });
    fs.writeFileSync(args.output, outContent, "utf-8");
    targetPath = args.output;
  }
  if (args.printMd) {
    console.log(outContent);
  } else {
    console.log(`Generated briefing: ${targetPath}`);
  }
  if (args.open) {
    const opener = process.platform === "darwin" ? "open" : process.platform === "win32" ? "start" : "xdg-open";
    spawnSync(opener, [targetPath], { stdio: "ignore" });
  }
  return 0;
}
