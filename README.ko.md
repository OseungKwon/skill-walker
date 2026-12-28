# skill-walker

[English](README.md) | **한국어**

> don't sleep. use skill-walker.

모델이 너무 빨리 좋아지니 지금 프롬프트나 도구를 깎지 말고 다음 모델을 기다리자는 이야기를 **대수면 이론(Big Sleep Theory)**이라고 합니다. 예전 모델의 약점을 메우려고 길게 적어둔 `SKILL.md`와 규칙은 모델이 좋아질수록 응답만 느려지고 매 턴 토큰을 먹는 짐이 됩니다. 반면 내가 풀려는 문제와 통과 기준(평가셋)은 모델이 바뀌어도 그대로 남습니다.

`skill-walker`는 로컬과 프로젝트에 깔린 Claude Code, Codex, Antigravity, Cursor 스킬과 규칙을 점검하고 개선합니다. 최근 30일 실제 사용 로그로 안 쓰는 스킬을 찾고, 스킬 없음(`Bare`)과 비교해 축소·삭제 대상을 가려냅니다. 남길 스킬은 실패 원인을 먼저 진단한 뒤 수정안 A(품질 보완 + `references/` 무손실 분리)와 수정안 B(`scripts/` 코드 재설계)를 생성하고, **4중 무손실 대체 게이트(`SAFE_TO_REPLACE`)**와 Diff 승인을 통과할 때만 백업 후 반영합니다.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/architecture-dark.png">
  <img alt="skill-walker architecture diagram" src="docs/architecture-light.png">
</picture>

## 시작하기

Node.js 22+ 환경에서 별도 서버나 런타임 의존성 없이 로컬로 동작합니다.

```bash
# 설치 없이 로컬 스킬 바로 점검 (AI 호출 0회)
npx skill-walker

# 현재 프로젝트의 스킬/규칙까지 함께 점검
npx skill-walker discover --project

# 설치된 에이전트(Antigravity, Claude Code, Codex)에 등록
npx skill-walker@latest install --clean-duplicates
```

기본 사용 흐름:

```bash
# 1. 안 쓰는 스킬, 너무 긴 스킬, 중복 복사본, 트리거 겹침 확인
npx skill-walker

# 2. 스킬 없음(Bare)과 비교하고 축소안 / scripts/ 분리안 생성
npx skill-walker auto <스킬이름>

# 3. Diff 확인 후 백업하고 반영
npx skill-walker promote <스킬이름> challenger_b
npx skill-walker promote <스킬이름> challenger_b --apply
```

## 다른 도구와의 차이

| 도구 | 주로 하는 일 | `skill-walker` |
| :--- | :--- | :--- |
| 린터 (`skills-lint`, `skillscore`) | 문법, 프론트매터 정적 검사 | 최근 30일 실제 사용 로그 집계, 에이전트 간 중복 드리프트, 한/영 트리거 겹침 탐지 |
| 평가기 (`SkillEvaluator`, `Promptfoo`) | 출력 채점 | 스킬 없음(`Bare`) 대비 은퇴 판정, 수정안 A(프롬프트 축소) / 수정안 B(`scripts/` 분리) 병렬 생성 |
| `skill-creator` | 단일 스킬 작성 및 편집 | 전체 스킬 포트폴리오 정기 점검, holdout 격리 검증, `BRIEFING.md` 기반 승인 |

## 동작 방식

- **스캔 경로**: `~/.agents/skills`, `~/.claude/skills`, `~/.codex/skills`, `~/.gemini/skills`, `~/.cursor/rules` (`--project`로 현재 레포 포함). 대화 로그는 `~/.skill-walker/cache/usage-index.json`에 증분 캐시합니다. `--ci`는 AI 호출 없이 동작하며 문제 시 `exit 2`로 종료합니다 ([CI 예시](docs/ci-workflow.example.yml)).
- **4중 무손실 대체 게이트 (`SAFE_TO_REPLACE`)**: `prep`이 원본 `SKILL.md` 섹션·`references/`·`scripts/`를 `inventory.json`으로 추출하고, 복잡도별 평가 개수 3가지 안과 **예상 소요 시간**, 미검증 기능 목록을 안내합니다. `promote --apply`는 (1) 기능 보존 100%(분리 파일의 `SKILL.md` 안내 포인터 포함), (2) 평가 커버리지 100%, (3) 케이스 단위 회귀 0건, (4) 품질 향상 또는 지연 악화 없는 상시 로딩 30% 이상 절감을 모두 충족할 때만 허용합니다.
- **벤치마크 연동 개선 및 속도 최적화**: `auto`는 수정안 생성 전 현재 스킬의 `dev` 실패 원인을 먼저 수집해 수정안 A·B에 반영하며, 기능 누락 수정안 조기 스킵과 평가 단계 `low` 추론 분리로 실행 시간을 줄입니다.
- **기본 AI 비교 및 안전장치**: 모든 평가에 스킬 없음(`Bare`)을 포함합니다. 후보 생성 중에는 `evals/holdout.yaml`에 접근할 수 없도록 격리하며, `promote --apply`는 계약과 번들 해시를 확인한 뒤 원본을 백업하고 반영합니다.
- **재현 가능한 벤치마크**: LLM 채점 편향 없는 결정론적 검증기와 병렬 실행(`--jobs`) 스크립트를 [benchmarks/](benchmarks/README.md)에 제공합니다.
- **실행 백엔드 (`default_backend: auto`)**:
  1. `host`: Antigravity, Claude Code, Codex 앱, Cursor 채팅 안에서는 `~/.skill-walker/jobs/` 작업 파일로 위임해 중첩 샌드박스 인증 오류를 피합니다.
  2. `cli`: 일반 터미널에서는 `PATH`와 macOS `.app` 번들에서 `claude`, `codex`, `agy`를 찾아 실행합니다.
  3. `api`: `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `OLLAMA_HOST`가 있으면 Node 22 내장 `fetch`로 호출합니다.
- **리포트**: 점검 요약과 우선순위는 `~/.skill-walker/reports/BRIEFING.md`에 기록합니다 ([DESIGN.md](DESIGN.md)).

## 명령어

핵심 명령어는 `npx skill-walker --help`, 전체 목록은 `npx skill-walker --help --all`로 볼 수 있습니다.

```bash
npx skill-walker                              # 로컬 스킬 점검 (discover와 동일)
npx skill-walker auto <스킬>                  # Bare 비교 + Track A/B 생성 + 검증
npx skill-walker promote <스킬> <후보>        # Diff 미리보기 (--apply로 백업 후 반영)
npx skill-walker view --print                 # BRIEFING.md 갱신 및 출력
npx skill-walker doctor                       # Node, CLI, 채팅 세션, API, 로그 확인
npx skill-walker install --clean-duplicates   # 설치된 에이전트에 등록
```

<details>
<summary>나머지 명령어 (setup, walk, arena, evolve, capture, contract, verify, critic, radar, job, ci)</summary>

```bash
# 데이터 홈 초기화 및 미등록 스킬 등록
npx skill-walker setup && npx skill-walker discover --register

# 변경되거나 오래된 스킬 일괄 점검
npx skill-walker walk --dry-run
npx skill-walker walk

# CI 검사 (AI 호출 0회, 충돌/드리프트/비대화 시 exit 2)
npx skill-walker discover --project --ci --max-desc-tokens 1500

# 실패 사례 추가 (직접 입력 또는 로그 파일에서 추출)
npx skill-walker capture <스킬> --input "..." --expected "..." --reason "..."
npx skill-walker capture <스킬> --from-trace fail.log --split dev --dry-run

# 여러 모델 / 추론 강도 동시 비교
npx skill-walker arena <스킬> --split holdout --candidates champion,bare \
  --models claude:default@low,codex:default@medium

# 채팅 위임 작업 확인 및 일괄 제출
npx skill-walker job list
npx skill-walker job submit-batch <job_id> --file results.json --finalize

# 계약 초안 / 독립 검증 / 설계 진단 / 패턴 조사 / 상태
npx skill-walker contract <스킬> --init
npx skill-walker verify <스킬> challenger_b --from-arena
npx skill-walker critic <스킬>
npx skill-walker radar --topic "agent harness simplification"
npx skill-walker status
```

</details>

## 개발 및 참고 문서

```bash
git clone https://github.com/OseungKwon/skill-walker.git
cd skill-walker
npm install
npm run verify
```

- 브리핑 구조: [DESIGN.md](DESIGN.md)
- 계약 및 번들 해시 명세: [assets/skill-walker/references/contract-format.md](assets/skill-walker/references/contract-format.md)
- GitHub Actions CI 예시: [docs/ci-workflow.example.yml](docs/ci-workflow.example.yml)
