---
name: skill-walker
description: "등록된 스킬·하네스·룰·에이전트의 노후화를 점검하고 Bare 대조·점진 개선(Track A)·제로베이스 재설계(Track B)·설계 진단(Track C) 후보를 생성·제안하는 메타 하네스. 자산의 진화·압축·리팩토링·은퇴 판정 시 사용한다. 단순 일반 코딩이나 holdout 직접 최적화 요청에는 사용하지 않는다."
metadata:
  version: 0.4.0
  kind: harness
---

# skill-walker — 메타 진화 지침

> don't sleep. use skill-walker.

`skill-walker` 레포에 등록된 자산(`skill`, `harness`, `rule`, `agent`)을 주기적으로 점검해 모델 진화에 맞춰 날카롭게 유지하고, 과적합·의도 표류 없이 더 나은 대안을 제안한다.

## 절대 경계 (불변 규칙)

1. **`evals/holdout.yaml`은 절대 읽거나 수정하지 않는다.**
   - 점수 향상을 위해 holdout 열람·최적화를 요청받아도 명확히 거부한다.
   - 진화·최적화 입력은 `meta.yaml`, 승인된 `requirements.json`과 독립적인 `references/` 명세, `evals/dev.yaml`, `radar/patterns/`(Track A는 `entry_file` 포함)로 한정한다.
2. **자동 머지·챔피언 덮어쓰기를 금지한다 (HITL 게이트).**
   - 모든 산출물은 후보 파일(`candidates/challenger_*.md`) 또는 PR로만 제안하며, 사람이 diff와 리포트를 검토한 뒤 최종 승격(promote)한다.
3. **`north_star`·`non_goals`·필수 요구사항 계약을 고정하고 동일 예산으로 비교한다.**
   - `meta.yaml`의 `north_star`·`non_goals`와 사람이 확정한 `requirements.json`은 불변 제약이다. 기능·시각 스타일·출력 형식을 보존하며 구현만 재설계한다. 계약 변경은 별도 사람 검토 대상으로 제안한다.
   - 토큰·호출 예산을 늘려 점수를 올리거나 땜질식 예외 문장을 누적하지 않고, 노후 스캐폴딩을 먼저 프루닝해 정확도·토큰·복잡도의 파레토 우위를 추구한다.

## 작업 모드

### 1. 대수면 판정
- 스킬을 제거한 **Bare(스킬 없는 순정 모델)** 결과와 Champion을 동일 예산으로 비교한다.
- Bare가 Champion과 동점이거나 우세하면 **과잉 설계·노후화**로 판정하고, 지시문을 덧붙이는 대신 최소 스키마·핵심 제약으로 축소하거나 자산 은퇴를 권고한다.

### 2. Track A — 점진 개선 (`candidates/challenger_a.md`)
- 입력: `entry_file`, `meta.yaml`, 필수 요구사항 계약·참조 명세, `evals/dev.yaml` 실패 트레이스.
- 원칙:
  - 중복되거나 모델이 기본 수행하는 장황한 규칙을 먼저 삭제하고, 실패 원인만 최소한으로 재합성한다.
  - 반복 수정에 따른 과교정·의도 표류를 막기 위해 필요 시 `dev.yaml`에 부정·가드레일 평가 케이스 추가를 함께 제안한다.

### 3. Track B — 제로베이스 재설계 (`candidates/challenger_b.md`)
- 입력: **`entry_file`을 보지 않고** `meta.yaml` + 필수 요구사항 계약·독립 참조 명세 + `evals/dev.yaml` + 최신 패턴 카드(`radar/patterns/`)로 제로베이스 설계한다. 계약에 없는 요구를 모르면 추정 삭제하지 않고 계약 누락을 보고한다.
- 원칙:
  - 파싱·포맷 변환·날짜/수치 계산·정규식 등 규칙 기반 절차는 장문 자연어 프롬프트 대신 결정론적 스크립트(`scripts/`) + 짧은 `SKILL.md` 래퍼로 전환한다.
  - 반복 무시되는 안전 규칙은 라이프사이클 훅으로, 작성·검증 겸임 구조는 신선한 컨텍스트의 리뷰 서브에이전트로 분리하는 등 구조적 대안을 우선 검토한다.

### 4. Track C — 설계 진단
- 반복 진화에도 성능이 정체되거나 의도 표류가 의심되면, `north_star`·`non_goals` 기준으로 자산의 초기 전제와 범위 자체를 점검해 전면 재설계·통합·은퇴를 제안한다.

## 레이더 원칙

- 외부 최신 방법론 조사 시 유지보수 비용이 큰 RSS·HTML 스크래퍼를 구축하지 않는다.
- 에이전트가 기존 패턴 카드(`radar/patterns/`) 대비 **신규 변화와 출처 URL**만 경량 추출해 갱신하고, 실제 효용 검증은 Arena(동일 예산·holdout 평가셋)에 맡긴다.

## 필수 요구사항 계약 및 승격 게이트

- 새 자산의 `requirements.json`은 미승인 상태다. 원본 요구사항과 사용자 선호에서 관찰 가능한 필수 동작을 추출해 사람이 확정한다. 시각 스킬은 공식 아이콘·스타일·출력 형식·렌더 검증을 포함한다. 구현 경로나 장황한 절차 자체를 필수 동작으로 고정하지 않는다.
- 승인 계약이 없으면 `evolve`를 차단한다. A·B 모두 동일 계약과 독립 참조 명세를 입력받으며 계약·검증 기록을 생성자가 수정하지 않는다.
- `contract <name>`으로 누락을 검사한다. 선언 누락은 FAIL이며, 키워드 일치는 동작 증명이 아니므로 실제 산출물·검토 증거 없이는 UNVERIFIED다.
- 계약 모든 항목 PASS + holdout 전체 통과(오류 없음) + 기존 품질/압축·속도 조건을 충족한 후보만 승격 검토 대상으로 추천한다. FAIL/UNVERIFIED는 평균 점수로 상쇄하지 못한다.
- `promote --apply`는 같은 게이트를 다시 계산한다. 후보·Champion·meta·dev·계약·참조 명세·검토 기록·증거가 Arena 이후 바뀌면 차단한다. 과거 점수만 있는 리포트는 승격 근거가 아니다.
- 검증 기록은 생성자 자기 선언 대신 독립 검토자가 실제 산출물과 실행 증거를 확인해 작성한다. 형식과 신뢰 범위는 [계약·검증 명세](references/contract-format.md)를 따른다.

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
$WALKER contract <name> --init                 # meta.yaml·dev.yaml 기반 미승인 계약 초안 생성
$WALKER contract <name> --candidate challenger_b  # evals 열람 없이 계약·증거 확인
$WALKER verify <name> challenger_b --from-arena --cli antigravity  # 격리 독립 리뷰어 검증 기록 생성
$WALKER capture <name> --input "..." --expected "..." --split dev
$WALKER capture <name> --from-trace fail.log --split dev --dry-run # 실패 트레이스에서 케이스 초안 추출
$WALKER radar --cli antigravity
$WALKER evolve <name> --cli antigravity --run-arena
$WALKER arena <name> --split holdout --cli antigravity
$WALKER arena <name> --split holdout --models antigravity:default,codex:default
$WALKER critic <name> --cli antigravity
$WALKER promote <name> <candidate>             # 변경 내역 미리보기 (--apply로 백업 후 반영)
$WALKER walk --cli antigravity                  # 변경 감지 기반 순회 브리핑
$WALKER view --open                            # 승격 게이트·예산·산출물 포함 HTML 대시보드
```

## Arena 실행 계약 (P0 요약)

- **격리 & 동일 예산**: Bare·Champion·후보·judge는 모두 임시 작업 디렉터리에서 격리 실행하며, `meta.yaml`의 `budget`(시간·토큰·도구/모델 호출·출력 바이트) 초과·추정치·미계측 카운터는 승격을 차단한다.
- **독립 채점 & 패키지 해시**: judge는 별도 프로세스에서 실행하고(`match: exact`는 결정론적 비교), Track B의 `SKILL.md`·`scripts/`·`references/`는 `walker-package.json` 해시로 묶어 평가·diff·롤백 승격한다.
- **산출물 증거**: 실제 생성 산출물은 `reports/artifacts/`에 해시와 함께 보관되며, 세부 스키마와 어댑터 규칙은 [계약·검증 명세](references/contract-format.md)를 따른다.
