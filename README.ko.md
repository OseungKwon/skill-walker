# skill-walker

[English](README.md) | **한국어**

> don't sleep. use skill-walker.

"AI가 너무 빨리 발전하니까, 지금 애써 배우고 만들지 말고 자고 있다가 다음 모델이 나오면 쓰자." 이런 주장을 **대수면 이론**이라고 합니다.

프롬프트, 스킬, 룰, 에이전트처럼 AI를 더 잘 쓰려고 만든 도구들에는 이 말이 꽤 들어맞습니다. 지금 모델이 못하는 걸 보완하려고 길게 써 둔 것들은, 더 좋은 모델이 나오면 필요가 없어집니다. 필요 없는 도구가 남아 있으면 AI가 오히려 느려지고 토큰만 더 씁니다.

그렇다고 가만히 기다리기만 할 수는 없습니다. 내가 풀고 싶은 문제가 무엇인지, 결과가 좋은지 나쁜지를 가리는 기준은 모델이 바뀌어도 계속 쓸 수 있기 때문입니다.

skill-walker는 이 점을 살려, 잠든 도구를 찾아 깨우거나 정리합니다.

- **오래 남길 것**: 풀고 싶은 문제와 평가 기준
- **언제든 바꿀 것**: 프롬프트, 스킬, 룰, 에이전트의 본문. 필요하면 다시 만들면 됩니다.
- **주기적으로 확인할 것**: 도구를 썼을 때와 안 썼을 때의 결과를 비교하고, 차이가 없다면 줄이거나 정리합니다.

사람은 브리핑([DESIGN.md](DESIGN.md))의 점검 결과를 보고 승인만 해 주세요.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/architecture-dark.png">
  <img alt="skill-walker Auto Pipeline architecture diagram" src="docs/architecture-light.png">
</picture>

## 빠른 시작 (설치 · 30초 수면 진단)

최신 Node LTS (Node 22+)만 있으면 별도 런타임 의존성 없이 단일 번들(`walker.mjs`) 또는 `npx`로 바로 실행됩니다.

```bash
# 1. 별도 설정 없이 바로 로컬 스킬 수면 진단 (Awake / Heavy / Asleep / Friction)
npx skill-walker discover

# 2. 실행 환경 점검 (Node LTS, PATH + .app 번들 CLI, 호스트 에이전트 위임, Direct API, 로그)
npx skill-walker doctor

# 3. 개인 데이터 홈 초기화 (~/.skill-walker/, 3단 로컬 모델 어댑터 자동 감지)
npx skill-walker setup
npx skill-walker discover --register
npx skill-walker view --print
```

- **3단 로컬 모델 어댑터 (`default_backend: auto`, 원격 서버 불필요)**:
  1. `PATH` 및 macOS `.app` 번들 내부 CLI(`claude`, `codex`, `agy`) 자동 탐색
  2. 터미널 CLI가 없는 데스크탑 앱(Codex App, Cursor, Antigravity 등)에서는 **호스트 에이전트 위임 모드(`walker job`)**로 기존 구독 그대로 실행
  3. 환경변수에 API 키(`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `OLLAMA_HOST`)가 있으면 Node 내장 `fetch`로 직접 호출
- **탐색 대상 경로**: `~/.agents/skills`, `~/.claude/skills`, `~/.codex/skills`, `~/.gemini/skills`, `~/.cursor/rules` (`--project` 옵션으로 현재 프로젝트의 `.agents/skills`, `.claude/skills`, `.codex/skills`, `.cursor/rules` 포함 가능)

## `skill-creator`와의 역할 구분

| 구분 | `skill-creator` | `skill-walker` |
| :--- | :--- | :--- |
| **역할** | 새 스킬 최초 제작 · 단일 스킬 대화형 편집 | 전체 포트폴리오 정기 순회 · 정리 판정 · 브리핑 승인 |
| **단위** | 지금 수정할 **스킬 1개** | 로컬·프로젝트의 **모든 스킬·룰 전체** |
| **고유 가치** | 초안 작성 · 대화형 튜닝 | **스킬 없음(`Bare`) 대조 정리 판정**, **트리거 충돌·중복 복사본 탐지**, **로컬 사용량 집계**, **holdout 격리·사람 Diff 승인** |

## 핵심 기능

1. **포트폴리오 즉시 진단 (`discover`, `discover --ci`)**
   - 설정 없이도 로컬 스킬·룰 폴더를 스캔해 **미등록 스킬**, **CLI 경로 간 중복 복사본(내용 불일치 드리프트)**, **스킬 간 `description` 트리거 충돌 의심 쌍**, **매 턴 상주 설명 토큰 & 긴 본문**, **최근 30일 미사용 후보**를 한 번에 보여줍니다.
   - `--ci` 모드는 LLM 호출 없이 고위험 충돌·중복 드리프트·원본 누락·토큰 상한 초과 시 `exit 2`로 PR을 차단합니다. ([GitHub Actions 예시](docs/ci-workflow.example.yml))
2. **스킬 없음 대조 정리 판정 (`Bare` 대조)**
   - 모든 비교 평가(`Arena`)에 스킬 없는 순정 모델(`Bare`)을 자동 포함합니다. 스킬이 없을 때와 점수가 사실상 동점이면 규칙을 덧붙이지 않고 축소·정리를 제안합니다.
3. **과적합·누락 차단 & 사람 승인 반영**
   - 개선 에이전트는 `evals/holdout.yaml`을 열람·수정할 수 없고, `dev.yaml`과 필수 규칙 계약(`requirements.json`)만으로 점진 개선안(Track A)·코드화 재설계안(Track B)을 만듭니다.
   - `promote`는 기본 읽기 전용 Diff 미리보기이며, 사람 승인 후 `--apply` 실행 시 원본을 자동 백업하고 반영합니다.
4. **사람 개입 최소화 + 개선 결과 리포트 (`prep`, `improve`)**
   - `prep`(`auto`가 자동 실행)이 스텁 본문 동기화와 미작성 템플릿 평가 케이스 제거를 대신합니다. 사람이 하는 일은 **장애 사례 제공 · 필수 규칙 승인 · 최종 반영 승인** 3가지뿐입니다.
   - `improve`는 "점수가 올랐다" 대신 **케이스별 이전 문제 → 지금**, 효율 변화(길이·토큰·지연·비용), 빠진 내용, 필수 규칙 유지 여부를 `reports/<asset>-improvement.md`로 보여줍니다.
5. **브리핑 중심 운영 (`BRIEFING.md`)**
   - 사람과 에이전트가 동일한 Markdown 브리핑(`~/.skill-walker/reports/BRIEFING.md`)을 보고 번호("1번 진행해", "4번 편입해줘")로 의사결정합니다.

---

## 주요 명령어

```bash
# 환경 사전 점검
python3 scripts/walker.py doctor

# 로컬 + 프로젝트 스킬 진단 / CI 게이트 (LLM 호출 0회)
python3 scripts/walker.py discover --project
python3 scripts/walker.py discover --project --ci --max-desc-tokens 1500

# 미등록 로컬 스킬 편입 및 일괄 순회
python3 scripts/walker.py discover --register
python3 scripts/walker.py walk --dry-run
python3 scripts/walker.py walk

# 운영 브리핑 갱신 및 출력
python3 scripts/walker.py view --print

# 후보 Diff 미리보기 및 사람 승인 후 안전 반영 (원본 자동 백업)
python3 scripts/walker.py promote <asset> <candidate>
python3 scripts/walker.py promote <asset> <candidate> --apply
```

<details>
<summary>개별 · 고급 명령어 보기 (auto, arena, capture, radar, critic, contract, verify, test)</summary>

```bash
# 단일 자산 전체 파이프라인 (evolve → holdout 평가 → 검증 → 요약)
python3 scripts/walker.py auto <asset> --dry-run
python3 scripts/walker.py auto <asset>

# 실사용 실패 사례를 dev 평가셋에 즉시 추가 (또는 로그 트레이스에서 자동 추출)
python3 scripts/walker.py capture <asset> --input "..." --expected "..." --reason "..."
python3 scripts/walker.py capture <asset> --from-trace fail.log --split dev --dry-run

# 비교 평가 (크로스 모델 / 추론 수준 스윕 지원)
python3 scripts/walker.py arena <asset> --split holdout
python3 scripts/walker.py arena <asset> --split holdout --candidates champion,bare \
  --models claude:default@low,codex:default@medium

# 필수 규칙 계약 초안 생성 / 독립 검증 / Track C 설계 진단 / 최신 동향 레이더
python3 scripts/walker.py contract <asset> --init
python3 scripts/walker.py verify <asset> challenger_b --from-arena
python3 scripts/walker.py critic <asset>
python3 scripts/walker.py radar --topic "agent harness simplification"

# 전체 상태 확인 및 유닛 테스트
python3 scripts/walker.py status
python3 -m unittest discover -s assets/skill-walker/tests -v
```

</details>

---

## 디렉터리 구조

```text
[엔진 레포: skill-walker]
├── assets/skill-walker/       # 단독 배포 가능한 스킬 패키지 (SKILL.md, scripts/, references/, templates/)
├── docs/                      # 아키텍처 다이어그램, CI 워크플로 예시
├── radar/patterns/            # 기준 패턴 카드 (2026-12-baseline.md)
└── scripts/walker.py          # 번들로 전달하는 얇은 CLI shim

[개인 데이터 홈: ~/.skill-walker/]  (--home 또는 SKILL_WALKER_HOME으로 변경)
├── walker.yaml                # CLI(auto)·모델·추론 수준·병렬·예산 설정
├── assets/<name>/             # 자산별 meta.yaml, requirements.json, evals/(dev, holdout)
├── radar/                     # 개인 조사 주제(queries.yaml), 인박스(inbox.md), 누적 패턴 카드
├── reports/BRIEFING.md        # 운영 브리핑 및 자산별 상세 리포트 (reports/assets/<name>.md)
└── backups/                   # promote --apply 시 원본 자동 백업
```

## 상세 문서

- 브리핑 구조 및 의사결정 흐름: [DESIGN.md](DESIGN.md)
- 계약·검증 기록·예산·패키지 해시 명세: [assets/skill-walker/references/contract-format.md](assets/skill-walker/references/contract-format.md)
- GitHub Actions CI 게이트 예시: [docs/ci-workflow.example.yml](docs/ci-workflow.example.yml)
