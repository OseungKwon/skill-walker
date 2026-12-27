/**
 * Great Sleep (대수면 이론) portfolio classification: Awake / Heavy / Asleep / Friction.
 */

export type SleepState = "awake" | "heavy" | "asleep" | "friction";

export interface BareVerdict {
  badge: string;
  delta: number | null;
  state: "awake" | "asleep" | "drag" | "untested";
}

export interface SleepSkillEntry {
  name: string;
  state: SleepState;
  reasons: string[];
  action: string;
  desc_tokens: number;
  body_tokens: number;
  bare_delta: number | null;
}

export interface SleepDiagnosis {
  total: number;
  counts: Record<SleepState, number>;
  awake_pct: number;
  asleep_or_heavy_pct: number;
  reclaimable_desc_tokens: number;
  reclaimable_pct: number;
  headline: string;
  priorities: SleepSkillEntry[];
  items: SleepSkillEntry[];
}

export function bareVerdict(championScore: number | null | undefined, bareScore: number | null | undefined): BareVerdict {
  if (typeof championScore !== "number" || typeof bareScore !== "number") {
    return { badge: "아직 비교 전", delta: null, state: "untested" };
  }
  const delta = Math.round((championScore - bareScore) * 10) / 10;
  if (delta >= 5) {
    return { badge: `효과 있음 (스킬 없음 대비 +${delta.toFixed(1)}점)`, delta, state: "awake" };
  }
  if (delta <= -5) {
    return { badge: `오히려 방해 (스킬 없음 대비 ${delta.toFixed(1)}점 — 삭제 추천)`, delta, state: "drag" };
  }
  const sign = delta >= 0 ? "+" : "";
  return { badge: `효과 비슷 (스킬 없음과 ${sign}${delta.toFixed(1)}점 — 지워도 됨)`, delta, state: "asleep" };
}

export function classifyPortfolioSleep(
  portfolio: Record<string, any>,
  bareDeltas: Record<string, number | null> = {},
): SleepDiagnosis {
  const skills: Array<Record<string, any>> = (portfolio.skills ?? []).filter(
    (s: any) => s.status === "registered" || s.status === "unregistered",
  );
  const bloatedSet = new Map<string, string[]>();
  for (const b of portfolio.bloated ?? []) {
    bloatedSet.set(b.name, b.reasons ?? []);
  }
  const frictionMap = new Map<string, string[]>();
  for (const c of portfolio.collisions ?? []) {
    if (c.severity === "high" || c.both_lack_boundary) {
      frictionMap.set(c.skill_a, [...(frictionMap.get(c.skill_a) ?? []), `${c.skill_b}와 역할이 겹침`]);
      frictionMap.set(c.skill_b, [...(frictionMap.get(c.skill_b) ?? []), `${c.skill_a}와 역할이 겹침`]);
    }
  }
  for (const d of portfolio.duplicate_copies ?? []) {
    const msg = d.content_differs ? "다른 폴더에 내용이 다른 복사본이 있음" : "여러 폴더에 똑같은 파일이 중복됨";
    frictionMap.set(d.name, [...(frictionMap.get(d.name) ?? []), msg]);
  }
  const unusedSet = new Set<string>((portfolio.usage?.unused_skills ?? []) as string[]);

  const items: SleepSkillEntry[] = [];
  const counts: Record<SleepState, number> = { awake: 0, heavy: 0, asleep: 0, friction: 0 };

  for (const s of skills) {
    const name = String(s.name);
    const delta = name in bareDeltas ? bareDeltas[name] : null;
    const fric = frictionMap.get(name) ?? [];
    const bloat = bloatedSet.get(name) ?? [];
    const isUnused = unusedSet.has(name);

    let state: SleepState = "awake";
    const reasons: string[] = [];
    let action = "그대로 쓰기";

    if (delta !== null && delta <= 2) {
      state = "asleep";
      reasons.push(
        delta < -2
          ? `스킬 없음보다 오히려 못함 (${delta.toFixed(1)}점)`
          : `스킬 없음과 차이 없음 (${delta >= 0 ? "+" : ""}${delta.toFixed(1)}점)`,
      );
      if (isUnused) reasons.push(`최근 ${portfolio.usage?.days ?? 30}일간 안 씀`);
      action = "삭제 추천";
    } else if (fric.length > 0) {
      state = "friction";
      reasons.push(...fric.slice(0, 2));
      action = "중복 정리 · 역할 나누기";
    } else if (isUnused) {
      state = "asleep";
      reasons.push(`최근 ${portfolio.usage?.days ?? 30}일간 한 번도 안 씀`);
      if (bloat.length > 0) reasons.push("내용도 김");
      action = "안 쓰면 삭제 검토";
    } else if (bloat.length > 0) {
      state = "heavy";
      reasons.push("설명이 너무 길어 AI가 느려질 수 있음");
      action = "핵심만 남기고 짧게 줄이기";
    } else {
      state = "awake";
      if (delta !== null && delta > 2) reasons.push(`스킬 없음 대비 +${delta.toFixed(1)}점 더 잘함`);
      else reasons.push("잘 쓰이고 있고 문제없음");
    }

    counts[state]++;
    items.push({
      name,
      state,
      reasons,
      action,
      desc_tokens: Number(s.desc_tokens ?? 0),
      body_tokens: Number(s.body_tokens ?? 0),
      bare_delta: delta,
    });
  }

  const total = skills.length;
  const awakePct = total > 0 ? Math.round((counts.awake / total) * 100) : 100;
  const nonAwake = total - counts.awake;
  const asleepOrHeavyPct = total > 0 ? Math.round((nonAwake / total) * 100) : 0;

  const totalDesc = Number(portfolio.summary?.total_desc_tokens ?? 0);
  const reclaimableDesc = items
    .filter((i) => i.state === "asleep" || i.state === "friction")
    .reduce((acc, i) => acc + i.desc_tokens, 0);
  const reclaimablePct = totalDesc > 0 ? Math.round((reclaimableDesc / totalDesc) * 100) : 0;

  const headline =
    total === 0
      ? "설치된 스킬이 아직 없습니다."
      : nonAwake === 0
        ? `스킬 ${total}개가 모두 깔끔하게 잘 쓰이고 있어요.`
        : `스킬 ${total}개 중 ${nonAwake}개는 안 쓰거나 너무 길어서 정리가 필요해요.`;

  const priorityRank: Record<SleepState, number> = { asleep: 0, friction: 1, heavy: 2, awake: 3 };
  const priorities = items
    .filter((i) => i.state !== "awake")
    .sort(
      (a, b) =>
        priorityRank[a.state] - priorityRank[b.state] ||
        b.body_tokens - a.body_tokens ||
        a.name.localeCompare(b.name),
    );

  return {
    total,
    counts,
    awake_pct: awakePct,
    asleep_or_heavy_pct: asleepOrHeavyPct,
    reclaimable_desc_tokens: reclaimableDesc,
    reclaimable_pct: reclaimablePct,
    headline,
    priorities,
    items,
  };
}
