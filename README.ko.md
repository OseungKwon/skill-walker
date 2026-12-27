# skill-walker

[English](README.md) | **한국어**

> don't sleep. use skill-walker.

AI 모델이 너무 빠르게 발전하니 지금 애써 프롬프트나 도구를 만들지 말고 다음 모델을 기다리자는 이야기를 흔히 **대수면 이론**이라고 합니다. 실제로 예전 모델의 약점을 메우려고 길게 적어둔 스킬과 규칙은 모델이 좋아질수록 응답만 느려지고 매 턴 토큰을 잡아먹는 짐이 됩니다. 하지만 정작 **내가 풀려는 문제와 통과 기준(평가셋)**은 모델이 바뀌어도 그대로 남습니다.

`skill-walker`는 이런 대수면 이론의 현실을 전제로, 잠든 스킬을 찾아 깨우거나 과감히 정리합니다. 로컬과 프로젝트에 설치된 스킬(`SKILL.md`)과 규칙을 점검해 안 쓰거나 너무 긴 스킬, 설명이 겹치는 스킬을 찾아내고, **현재 스킬**과 **스킬 없음(기본 AI)** 결과를 직접 비교해 줄이거나 뺄 대상을 가려냅니다. 수정안은 바로 덮어쓰지 않고 Diff와 브리핑([DESIGN.md](DESIGN.md))을 확인한 뒤 승인할 때만 안전하게 반영합니다.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/architecture-dark.png">
  <img alt="skill-walker architecture diagram" src="docs/architecture-light.png">
</picture>

## 빠른 설치 및 시작

**Node.js 22+** 환경이라면 별도 설정이나 원격 서버 없이 아래 명령으로 바로 설치하고 실행할 수 있습니다.

### 빠른 설치

```bash
# 설치된 에이전트(Antigravity · Claude Code · Codex)에 한 번에 등록 (업데이트도 동일 명령)
npx skill-walker@latest install --clean-duplicates

# (선택) 터미널에서 skill-walker 명령을 바로 쓰고 싶다면 전역 설치
npm install -g skill-walker

# (개발자용) 로컬 레포와 심볼릭 링크로 연결해 빌드·릴리스 시 즉시 반영
node dist/walker.mjs install --link --clean-duplicates
```

`npx skill-walker install`은 컴퓨터에 설치된 Antigravity(`~/.gemini/config/plugins/skill-walker`), Claude Code(`~/.claude/skills/skill-walker`), Codex(`~/.codex/skills/skill-walker`)를 자동으로 감지해 각 도구가 읽는 위치에 중복 없이 등록합니다 (`--target agy,claude,codex`, `uninstall` 지원).

### 빠른 시작

```bash
# 1. 내 컴퓨터에 설치된 스킬 바로 점검 (AI 호출 없음)
npx skill-walker discover

# 2. 실행 환경 확인 및 ~/.skill-walker 브리핑 생성
npx skill-walker doctor
npx skill-walker setup && npx skill-walker discover --register && npx skill-walker view --print
```

---

## 실행 환경 자동 선택 (`default_backend: auto`)

터미널 CLI를 따로 설치하지 않은 데스크탑 앱 환경에서도 기존 구독이나 로컬 설정을 그대로 활용해 동작합니다.

1. **채팅 앱 위임 (`host`)**: Antigravity, Codex 앱, Cursor, Claude Code 채팅 세션 안에서는 중첩 실행 시 발생할 수 있는 로그인 오류를 피하기 위해 `~/.skill-walker/jobs/` 작업 파일로 위임합니다. 완료된 결과는 `job submit-batch <job_id> --file results.json --finalize` 한 번으로 제출하고 마감할 수 있습니다.
2. **로컬 CLI (`cli`)**: 일반 터미널에서는 `PATH`와 macOS `.app` 번들 내부에서 `claude`, `codex`, `agy`를 자동으로 찾아 실행합니다.
3. **Direct API (`api`)**: `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `OLLAMA_HOST` 중 하나가 설정되어 있으면 Node 내장 `fetch`로 직접 호출합니다.

기본적으로 `~/.agents/skills`, `~/.claude/skills`, `~/.codex/skills`, `~/.gemini/skills`, `~/.cursor/rules`를 스캔하며, `--project` 옵션을 붙이면 현재 프로젝트의 `.agents/skills`, `.claude/skills`, `.codex/skills`, `.cursor/rules`도 함께 점검합니다.

## `skill-creator`와 뭐가 다른가요?

| | `skill-creator` | `skill-walker` |
| :--- | :--- | :--- |
| **하는 일** | 새 스킬을 처음 만들거나 단일 스킬을 대화형으로 수정 | 설치된 스킬 전체를 정기적으로 점검하고 불필요한 부분을 정리 |
| **대상** | 지금 수정하려는 스킬 1개 | 로컬과 프로젝트에 있는 모든 스킬과 규칙 |
| **차이점** | 초안 작성과 세부 문구 다듬기에 집중 | **스킬 없음(기본 AI)과 점수 비교**, 설명 겹침·중복 파일 탐지, 최근 30일 사용량 집계, 백업 후 승인 반영 |

## 주요 기능

- **스킬 상태 진단 (`discover`, `discover --ci`)**: 모든 스킬을 `잘 쓰는 중 / 너무 김 / 안 씀 / 겹침·중복`으로 분류해 정리 우선순위를 보여줍니다. 최근 30일 대화 로그는 파일 크기와 수정시각 기준으로 캐시(`~/.skill-walker/cache/usage-index.json`)해 바뀐 파일만 빠르게 다시 읽습니다. `--ci` 옵션은 AI 호출 없이 동작하며 문제가 발견되면 `exit 2`로 종료합니다. ([CI 예시](docs/ci-workflow.example.yml))
- **기본 AI 비교 & 묶음 채점 (`arena`)**: 모든 평가에 **스킬 없음(기본 AI)** 결과를 함께 포함해, 스킬을 빼도 성능이 같거나 더 낫다면 축소나 정리를 제안합니다. 같은 케이스의 후보 출력은 한 번에 묶어 채점(Batch Judge)하므로 채점 모델 호출 수를 크게 줄일 수 있습니다.
- **수정안 병렬 생성 & 안전 반영 (`evolve`, `promote`)**: 수정안 A(짧게 다듬기)와 수정안 B(반복 규칙을 코드로 분리)를 병렬로 생성하며, 최종 평가셋(`evals/holdout.yaml`)은 수정 과정에서 아예 접근하지 못하도록 격리합니다. `promote`는 기본적으로 Diff 미리보기만 출력하고, `--apply`를 붙였을 때만 원본을 백업한 뒤 반영합니다.
- **브리핑 파일 (`BRIEFING.md`)**: 점검 결과와 추천 행동을 `~/.skill-walker/reports/BRIEFING.md` 한 파일에 모아두어, 번호만 골라 다음 단계를 진행할 수 있습니다.

---

## 자주 쓰는 명령어

```bash
# 버전 및 환경 확인
npx skill-walker --version
npx skill-walker doctor

# 로컬 + 프로젝트 점검 / CI 검사 (AI 호출 0회)
npx skill-walker discover --project
npx skill-walker discover --project --ci --max-desc-tokens 1500

# 미등록 스킬 등록 및 변경된 스킬 일괄 점검
npx skill-walker discover --register
npx skill-walker walk --dry-run
npx skill-walker walk

# 브리핑 갱신 및 출력
npx skill-walker view --print

# Diff 확인 후 백업하고 반영
npx skill-walker promote <asset> <candidate>
npx skill-walker promote <asset> <candidate> --apply
```

<details>
<summary>나머지 명령어 (auto, arena, evolve, job, capture, radar, critic, contract, verify)</summary>

```bash
# 스킬 1개 전체 점검 (수정안 생성 -> 평가 -> 검증 -> 요약)
npx skill-walker auto <asset> --dry-run
npx skill-walker auto <asset>

# 실패 사례를 dev 평가셋에 추가 (로그 파일에서 추출 가능)
npx skill-walker capture <asset> --input "..." --expected "..." --reason "..."
npx skill-walker capture <asset> --from-trace fail.log --split dev --dry-run

# 여러 모델 / 추론 강도 동시 비교
npx skill-walker arena <asset> --split holdout --candidates champion,bare \
  --models claude:default@low,codex:default@medium

# 채팅 위임 작업 확인 및 일괄 제출
npx skill-walker job list
npx skill-walker job submit-batch <job_id> --file results.json --finalize

# 계약 초안 / 독립 검증 / 설계 진단 / 패턴 조사 / 상태
npx skill-walker contract <asset> --init
npx skill-walker verify <asset> challenger_b --from-arena
npx skill-walker critic <asset>
npx skill-walker radar --topic "agent harness simplification"
npx skill-walker status
```

</details>

---

## 개발 및 배포

```bash
git clone https://github.com/OseungKwon/skill-walker.git
cd skill-walker
npm install

# 빌드(dist + 스킬 + Antigravity 플러그인 동기화), 타입체크, E2E 테스트
npm run verify

# 커밋 메시지 검사 훅 활성화
npm run setup:hooks

# 버전 올리고 npm + GitHub Release 배포
npm run release -- patch --dry-run
npm run release -- patch --push
```

## 폴더 구조

```text
[레포: skill-walker]
├── src/                       # TypeScript 소스
├── dist/walker.mjs            # npm 배포용 단일 번들 (Node 22+, 런타임 의존성 없음)
├── assets/skill-walker/       # 공용 스킬 패키지 (SKILL.md, scripts/walker.mjs, references/, templates/)
├── plugins/antigravity/       # Antigravity 플러그인 번들 (빌드 시 자동 동기화)
├── .claude-plugin/            # Claude Code 플러그인 · 마켓플레이스 매니페스트
├── scripts/                   # build.mjs, release.mjs, validate-commit-msg.mjs
├── tests/                     # E2E 테스트
└── docs/                      # 구조도, CI 예시

[데이터 홈: ~/.skill-walker/]  (--home 또는 SKILL_WALKER_HOME으로 변경 가능)
├── walker.yaml                # 백엔드(auto)·모델·병렬·예산 설정
├── assets/<name>/             # 스킬별 meta.yaml, requirements.json, evals/(dev, holdout)
├── jobs/                      # 채팅 위임 작업 파일
├── cache/                     # 생성·채점 캐시, 대화 로그 증분 캐시(usage-index.json)
├── reports/BRIEFING.md        # 브리핑 및 스킬별 리포트
└── backups/                   # promote --apply 시 원본 백업
```

## 참고 문서

- 브리핑 구조: [DESIGN.md](DESIGN.md)
- 계약 · 검증 · 패키지 해시 명세: [assets/skill-walker/references/contract-format.md](assets/skill-walker/references/contract-format.md)
- GitHub Actions CI 예시: [docs/ci-workflow.example.yml](docs/ci-workflow.example.yml)
