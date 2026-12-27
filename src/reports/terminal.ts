/**
 * Terminal renderer for the Great Sleep (Awake vs Asleep) diagnosis card.
 */
import { SleepDiagnosis, SleepState } from "../diagnosis/sleep-model.js";
import { printTable } from "../core/workspace.js";

function bar(pct: number, width = 10): string {
  const filled = Math.max(0, Math.min(width, Math.round((pct / 100) * width)));
  return "█".repeat(filled) + "░".repeat(width - filled);
}

const STATE_ICON: Record<SleepState, string> = {
  awake: "🟢",
  heavy: "🟡",
  asleep: "😴",
  friction: "🔥",
};

export function printSleepDiagnosisCard(portfolio: Record<string, any>, sleep: SleepDiagnosis): void {
  const summary = portfolio.summary ?? {};
  console.log("skill-walker — don't sleep. use skill-walker.\n");
  console.log(`  ${sleep.headline}`);
  if (sleep.total > 0) {
    const awakeBar = bar(sleep.awake_pct, 10);
    const nonAwakeBar = bar(sleep.asleep_or_heavy_pct, 10);
    console.log(
      `  Awake ${awakeBar} ${sleep.awake_pct}% (${sleep.counts.awake})  │  ` +
        `Asleep/Heavy/Friction ${nonAwakeBar} ${sleep.asleep_or_heavy_pct}% ` +
        `(😴 ${sleep.counts.asleep} · 🔥 ${sleep.counts.friction} · 🟡 ${sleep.counts.heavy})`,
    );
  }
  const totalDesc = Number(summary.total_desc_tokens ?? 0);
  const totalBody = Number(summary.total_body_tokens ?? 0);
  const reclaimNote =
    sleep.reclaimable_desc_tokens > 0
      ? ` (정리하면 AI가 매번 읽는 분량 -${sleep.reclaimable_pct}% 줄어듦)`
      : "";
  console.log(
    `  AI가 매번 미리 읽는 스킬 요약: ~${totalDesc.toLocaleString()} 토큰${reclaimNote}`,
  );
  if ((portfolio.scanned_dirs ?? []).length > 0) {
    console.log(`  확인한 폴더: ${(portfolio.scanned_dirs as string[]).join(", ")}`);
  }

  if (sleep.priorities.length > 0) {
    console.log("\n[정리하면 좋은 스킬]");
    const rows = sleep.priorities.slice(0, 8).map((item, idx) => [
      `${idx + 1}. ${STATE_ICON[item.state]} ${item.name}`,
      item.reasons.join(" · "),
      item.action,
    ]);
    printTable(["스킬", "왜 정리할까?", "추천 행동"], rows);
  }

  const unreg = portfolio.unregistered ?? [];
  if (unreg.length > 0) {
    console.log("\n[미등록 로컬 스킬]");
    printTable(
      ["Skill", "Lines", "Est. tokens", "Path"],
      unreg.map((s: any) => [s.name, String(s.lines), `~${Number(s.body_tokens).toLocaleString()}`, s.source_path]),
    );
  }

  const missing = portfolio.missing_sources ?? [];
  if (missing.length > 0) {
    console.log("\n[원본 파일 누락 (은퇴 대상)]");
    printTable(
      ["Asset", "Recorded path"],
      missing.map((m: any) => [m.name, m.source_path || "-"]),
    );
  }

  const dups = portfolio.duplicate_copies ?? [];
  if (dups.length > 0) {
    console.log("\n[경로 간 중복 복사본 (드리프트)]");
    printTable(
      ["Skill", "Status", "Primary path", "Duplicate path"],
      dups.map((d: any) => [
        d.name,
        d.content_differs ? "diverged (drift)" : "identical (symlink recommended)",
        d.primary_path,
        d.duplicate_path,
      ]),
    );
  }

  const usage = portfolio.usage ?? {};
  if ((usage.total_sessions ?? 0) > 0) {
    const days = Number(usage.days ?? 30);
    const sources: Array<Record<string, any>> = usage.sources ?? [];
    const okParts = sources
      .filter((s) => s.status === "ok" && s.sessions > 0)
      .map((s) => `${s.name} ${s.sessions}`);
    const denied = sources
      .filter((s) => s.status === "permission_denied" || s.status === "unreadable")
      .map((s) => String(s.name));
    let note = `${okParts.join(" · ")} sessions`;
    if (denied.length > 0) note += ` (${denied.join(", ")} skipped: access restricted)`;
    console.log(`\n[로컬 사용 기록 (최근 ${days}일)] ${note}`);
  }
}
