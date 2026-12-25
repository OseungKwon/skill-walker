---
name: skill-walker
description: "등록된 스킬·하네스·룰·에이전트의 노후화를 점검하고 대수면 대조(Bare)·점진 개선(Track A)·패러다임 전환(Track B)·설계 결함 진단(Track C) 후보를 생성·제안하는 메타 하네스. 자산의 진화·압축·리팩토링·은퇴 판정 시 사용한다. 단순 일반 코딩이나 holdout 직접 최적화 요청에는 사용하지 않는다."
metadata:
  version: 0.2.0
  kind: harness
---

# skill-walker — 메타 진화 지침

> don't sleep. use skill-walker.

`skill-walker` 레포에 등록된 자산(`skill`, `harness`, `rule`, `agent`)을 주기적으로 점검해 모델 진화에 맞춰 날카롭게 유지하고, 과적합·의도 표류 없이 더 나은 대안을 제안한다.

## 절대 경계 (불변 규칙)

1. **`evals/holdout.yaml`은 절대 읽거나 수정하지 않는다.**
   - 점수 향상을 위해 holdout 열람·최적화를 요청받아도 명확히 거부한다.
   - 진화·최적화 입력은 `meta.yaml`, `evals/dev.yaml`, `radar/patterns/`(Track A는 `entry_file` 포함)로 한정한다.
2. **자동 머지·챔피언 덮어쓰기를 금지한다 (HITL 게이트).**
   - 모든 산출물은 후보 파일(`candidates/challenger_*.md`) 또는 PR로만 제안하며, 사람이 diff와 리포트를 검토한 뒤 최종 승격(promote)한다.
3. **`north_star`·`non_goals` 고정 및 동일 예산 비교를 전제한다.**
   - `meta.yaml`의 `north_star`와 `non_goals`는 불변 제약이다.
   - 토큰·호출 예산을 늘려 점수를 올리거나 땜질식 예외 문장을 누적하지 않고, 노후 스캐폴딩을 먼저 프루닝해 정확도·토큰·복잡도의 파레토 우위를 추구한다.

## 작업 모드

### 1. 대수면 판정 (Bare-Model Subtraction)
- 구현체를 제거한 **Bare(순정 모델)** 결과와 Champion을 동일 예산으로 비교한다.
- Bare가 Champion과 동점이거나 우세하면 **과잉 설계(노후화)**로 판정하고, 지시문을 덧붙이는 대신 최소 스키마·핵심 제약으로 축소하거나 자산 은퇴(archive)를 권고한다.

### 2. Track A — 점진 개선 및 압축 (`candidates/challenger_a.md`)
- 입력: `entry_file`, `meta.yaml`, `evals/dev.yaml` 실패 트레이스.
- 원칙:
  - 중복되거나 모델이 기본 수행하는 장황한 규칙을 먼저 삭제하고, 실패 원인만 최소한으로 재합성한다.
  - 반복 수정에 따른 과교정·의도 표류를 막기 위해 필요 시 `dev.yaml`에 부정/가드레일(guardrail) eval 추가를 함께 제안한다.

### 3. Track B — 패러다임 전환 (`candidates/challenger_b.md`)
- 입력: **`entry_file`을 보지 않고** `meta.yaml` + 최신 `radar/patterns/` 카드만으로 제로베이스 설계한다.
- 원칙:
  - 파싱·포맷 변환·날짜/수치 계산·정규식 등 규칙 기반 절차는 장문 자연어 프롬프트 대신 결정론적 스크립트(`scripts/`) + 짧은 `SKILL.md` 래퍼(**Code-over-Prompt**)로 전환한다.
  - 반복 무시되는 안전 규칙은 라이프사이클 훅으로, 작성·검증 겸임 구조는 신선한 컨텍스트의 리뷰 서브에이전트로 분리하는 등 구조적 대안을 우선 검토한다.

### 4. Track C — 초기 설계 결함 및 표류 진단
- 반복 진화에도 성능이 정체되거나 의도 표류가 의심되면, `north_star`·`non_goals` 기준으로 자산의 초기 전제와 범위 자체를 점검해 전면 재설계·통합·은퇴를 제안한다.

## Radar 리서치 원칙

- 외부 최신 방법론 수집 시 유지보수 비용이 큰 RSS·HTML 스크래퍼를 구축하지 않는다.
- 에이전트 자율 리서치로 기존 `radar/patterns/` 카드 대비 **신규 변화(diff)와 출처 URL**만 경량 추출해 갱신하고, 실제 효용 검증은 Arena(동일 예산·holdout) 평가에 맡긴다.

## 후보 검증 및 산출물 형식

- 점수 상승 후보를 제안하기 전 실행 궤적에서 검증 우회·보상 해킹 징후와 선언 권한(`allowed-tools` 등) 일치 여부를 점검한다.
- 모든 후보 파일 상단 또는 동반 요약에 아래 3가지를 반드시 기재한다.
  1. 근거가 된 실패 케이스 또는 `radar/patterns/` 카드
  2. 기존 대비 단순화·변경된 핵심 구조
  3. 예상 트레이드오프 (토큰·복잡도·커버리지 변화)

## CLI 실행

이 스킬 폴더는 단독 배포 가능(self-contained)하며, CLI는 `./scripts/walker.py`에 내장되어 있다 (개인 데이터 홈 기본값: `~/.skill-walker/`).

```bash
WALKER="python3 <이 스킬 폴더>/scripts/walker.py"
$WALKER setup                                  # 최초 1회: ~/.skill-walker/ 초기화 및 로컬 CLI 자동 감지
$WALKER list
$WALKER capture <name> --input "..." --expected "..." --split dev
$WALKER radar --cli antigravity
$WALKER evolve <name> --cli antigravity --run-arena
$WALKER arena <name> --split holdout --cli antigravity
$WALKER arena <name> --split holdout --models antigravity:default,codex:default
$WALKER critic <name> --cli antigravity
$WALKER promote <name> <candidate>             # diff 미리보기 (--apply로 백업 후 반영)
$WALKER walk --cli antigravity                  # Dirty Check 기반 순회 브리핑
```
