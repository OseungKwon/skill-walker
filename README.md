# skill-walker

> don't sleep. use skill-walker.

"AI가 너무 빨리 발전하니까, 지금 애써 배우고 만들지 말고 자고 있다가 다음 모델이 나오면 쓰자." 이런 주장을 **대수면 이론**이라고 합니다.

프롬프트, 스킬, 룰, 에이전트처럼 AI를 더 잘 쓰려고 만든 도구들에는 이 말이 꽤 들어맞습니다. 지금 모델이 못하는 걸 보완하려고 길게 써 둔 것들은, 더 좋은 모델이 나오면 필요가 없어집니다. 필요 없는 도구가 남아 있으면 AI가 오히려 느려지고 토큰만 더 씁니다.

그렇다고 가만히 기다리기만 할 수는 없습니다. 내가 풀고 싶은 문제가 무엇인지, 결과가 좋은지 나쁜지를 가리는 기준은 모델이 바뀌어도 계속 쓸 수 있기 때문입니다.

skill-walker는 이 점을 살려, 잠든 도구를 찾아 깨우거나 정리합니다.

- **오래 남길 것**: 풀고 싶은 문제와 평가 기준
- **언제든 바꿀 것**: 프롬프트, 스킬, 룰, 에이전트의 본문. 필요하면 다시 만들면 됩니다.
- **주기적으로 확인할 것**: 도구를 썼을 때와 안 썼을 때의 결과를 비교하고, 차이가 없다면 줄이거나 정리합니다.

사람은 [BRIEFING.md](DESIGN.md)의 점검 결과를 보고 승인만 해 주세요.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/architecture-dark.png">
  <img alt="skill-walker Auto Pipeline architecture diagram" src="docs/architecture-light.png">
</picture>

## `skill-creator`와의 역할 구분

| 구분 | `skill-creator` | `skill-walker` |
| :--- | :--- | :--- |
| **역할** | 새 스킬 최초 제작 · 단일 스킬 대화형 편집 | 전체 포트폴리오 정기 순회 · 은퇴 판정 · 브리핑 승인 |
| **단위** | 지금 수정할 **스킬 1개** | 로컬의 **모든 스킬 전체** (`~/.agents`, `~/.claude`, `~/.codex`) |
| **고유 가치** | 초안 작성 · 대화형 튜닝 | **순정 모델 대조(`Bare`) 은퇴 판정**, **트리거 충돌·중복 복사본(드리프트) 탐지**, **holdout 격리·사람 Diff 승인** |

## 핵심 기능

1. **포트폴리오 자동 진단 (`discover`)**
   - 로컬 스킬 폴더를 스캔해 **미등록 스킬**, **CLI 경로 간 중복 복사본(내용 불일치 드리프트)**, **스킬 간 `description` 트리거 충돌 의심 쌍**, **매 턴 상주 설명 토큰 & 호출 시 로드되는 본문 비대화**를 한 번에 찾아냅니다.
2. **순정 모델 대조 은퇴 판정 (`Bare` 대조)**
   - 모든 비교 평가(`Arena`)에 스킬 없는 순정 모델(`Bare`)을 자동 포함합니다. 순정 모델과 점수가 사실상 동점이면 규칙을 덧붙이지 않고 축소·은퇴를 제안합니다.
3. **과적합·누락 차단 & 사람 승인 반영**
   - 개선 에이전트는 `evals/holdout.yaml`을 열람·수정할 수 없고, `dev.yaml`과 필수 규칙 계약(`requirements.json`)만으로 점진 개선안(Track A)·코드화 재설계안(Track B)을 만듭니다.
   - `promote`는 기본 읽기 전용 Diff 미리보기이며, 사람 승인 후 `--apply` 실행 시 원본을 자동 백업하고 반영합니다.
4. **사람 개입 최소화 + 개선 결과 리포트 (`prep`, `improve`)**
   - `prep`(`auto`가 자동 실행)이 스텁 본문 동기화와 미작성 템플릿 평가 케이스 제거를 대신합니다. 사람이 하는 일은 **장애 사례 제공 · 필수 규칙 승인 · 최종 반영 승인** 3가지뿐입니다.
   - `auto`는 두 개선안을 병렬 생성하고, 최종 비교 결과로 반영 가능성이 남은 후보만 후속 평가와 독립 검증에 넘깁니다. 실행 기록에 단계별 소요 시간을 저장합니다.
   - `improve`(`auto` 종료 시 자동 출력)는 "점수가 올랐다" 대신 **케이스별 이전 문제 → 지금**, 효율 변화(길이·토큰·지연·비용), 빠진 내용, 필수 규칙 유지 여부를 `reports/<asset>-improvement.md`로 보여줍니다.
5. **브리핑 중심 운영 (`BRIEFING.md`)**
   - 사람과 에이전트가 동일한 Markdown 브리핑(`~/.skill-walker/reports/BRIEFING.md`)을 보고 번호("1번 진행해", "4번 편입해줘")로 의사결정합니다.

---

## 사용법

Python 3.10+ 표준 라이브러리만 사용하며 별도 `pip install`이 필요 없습니다.

### 1. 채팅에서 쓰기 (권장)

- **전체 건강검진 & 브리핑 보기**: *"내 스킬들 정리해줘"* / *"겹치거나 비대한 스킬 찾아줘"* / *"`/skill-walker` 브리핑 보여줘"*
- **브리핑 번호로 승인·실행**: *"4번 미등록 스킬 전부 편입해줘"* / *"1번 진행해줘"* / *"2번 반영해줘"*
- **특정 스킬 은퇴·다이어트 점검**: *"`writing` 스킬 아직 필요한지 점검해줘"* (최초 필수 규칙 1회 확인 → 자동 완주 → 최종 반영 1회 승인)

### 2. CLI 핵심 명령어

```bash
# 최초 1회 초기화 (~/.skill-walker/ 생성 및 설치된 CLI 자동 감지)
python3 assets/skill-walker/scripts/walker.py setup

# 로컬 스킬 전체 진단 (미등록·중복 복사본·트리거 충돌·비대화, 읽기 전용)
python3 scripts/walker.py discover

# 미등록 로컬 스킬 한 번에 자동 편입
python3 scripts/walker.py discover --register

# 변경·노후 스킬 자동 편입 + 일괄 순회 (미리보기 / 실행)
python3 scripts/walker.py walk --dry-run
python3 scripts/walker.py walk

# 운영 브리핑(BRIEFING.md) 갱신 및 터미널 출력
python3 scripts/walker.py view --print

# 평가 전 사전 정리 / 무엇이 개선됐는지 리포트
python3 scripts/walker.py prep <asset>
python3 scripts/walker.py improve <asset> [candidate]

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
  --models antigravity:default@low,antigravity:default@medium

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

## 디렉터리 구조 (엔진 레포 · 개인 데이터 홈 분리)

```text
[엔진 레포: skill-walker]
├── assets/skill-walker/       # 단독 배포 가능한 스킬 패키지 (SKILL.md, scripts/, references/, templates/)
├── radar/patterns/            # 기준 패턴 카드 (2026-12-baseline.md)
└── scripts/walker.py          # 번들로 전달하는 얇은 CLI shim

[개인 데이터 홈: ~/.skill-walker/]  (--home 또는 SKILL_WALKER_HOME으로 변경)
├── walker.yaml                # CLI·모델·추론 수준·병렬·예산 설정
├── assets/<name>/             # 자산별 meta.yaml, requirements.json, evals/(dev, holdout)
├── radar/                     # 개인 조사 주제(queries.yaml), 인박스(inbox.md), 누적 패턴 카드
├── reports/BRIEFING.md        # 운영 브리핑 및 자산별 상세 리포트 (reports/assets/<name>.md)
└── backups/                   # promote --apply 시 원본 자동 백업
```

## 안전 경계 & 상세 문서

- **최종 평가셋 격리**: 개선·튜닝 중에는 `holdout.yaml`을 열람·수정하지 않습니다. 초기 세팅 단계에서 사용자가 요청한 경우에 한해 미작성 템플릿 제거와 사용자 제공 사례 등록(`capture --split holdout`)을 허용합니다.
- **격리 실행**: Bare·Champion·후보·judge는 모두 격리된 환경과 동일 예산(`meta.yaml`의 `budget`)에서 실행합니다.
- **게이트 모드**: 개인용 자산은 경량 `fast` 모드(`auto` 기본값), 보안·공유 자산은 계약·해시·독립 검증을 전수 확인하는 `strict` 모드를 지원합니다.
- **상세 설계 문서**:
  - 브리핑 구조 및 의사결정 흐름: [DESIGN.md](DESIGN.md)
  - 계약·검증 기록·예산·패키지 해시 명세: [assets/skill-walker/references/contract-format.md](assets/skill-walker/references/contract-format.md)
