---
name: skill-walker
description: "등록된 스킬·하네스·룰·에이전트의 노후화를 점검하고 대수면 대조(Bare)·점진 개선(Track A)·패러다임 전환(Track B)·설계 결함 진단(Track C) 후보를 생성·제안하는 메타 하네스. 자산의 진화·압축·리팩토링·은퇴 판정 시 사용한다. 단순 일반 코딩이나 holdout 직접 최적화 요청에는 사용하지 않는다."
metadata:
  version: 0.3.0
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

### 1. 대수면 판정 (Bare-Model Subtraction)
- 구현체를 제거한 **Bare(순정 모델)** 결과와 Champion을 동일 예산으로 비교한다.
- Bare가 Champion과 동점이거나 우세하면 **과잉 설계(노후화)**로 판정하고, 지시문을 덧붙이는 대신 최소 스키마·핵심 제약으로 축소하거나 자산 은퇴(archive)를 권고한다.

### 2. Track A — 점진 개선 및 압축 (`candidates/challenger_a.md`)
- 입력: `entry_file`, `meta.yaml`, 필수 요구사항 계약·참조 명세, `evals/dev.yaml` 실패 트레이스.
- 원칙:
  - 중복되거나 모델이 기본 수행하는 장황한 규칙을 먼저 삭제하고, 실패 원인만 최소한으로 재합성한다.
  - 반복 수정에 따른 과교정·의도 표류를 막기 위해 필요 시 `dev.yaml`에 부정/가드레일(guardrail) eval 추가를 함께 제안한다.

### 3. Track B — 패러다임 전환 (`candidates/challenger_b.md`)
- 입력: **`entry_file`을 보지 않고** `meta.yaml` + 필수 요구사항 계약·독립 참조 명세 + `evals/dev.yaml` + 최신 `radar/patterns/` 카드로 제로베이스 설계한다. 계약에 없는 요구를 모르면 추정 삭제하지 않고 계약 누락을 보고한다.
- 원칙:
  - 파싱·포맷 변환·날짜/수치 계산·정규식 등 규칙 기반 절차는 장문 자연어 프롬프트 대신 결정론적 스크립트(`scripts/`) + 짧은 `SKILL.md` 래퍼(**Code-over-Prompt**)로 전환한다.
  - 반복 무시되는 안전 규칙은 라이프사이클 훅으로, 작성·검증 겸임 구조는 신선한 컨텍스트의 리뷰 서브에이전트로 분리하는 등 구조적 대안을 우선 검토한다.

### 4. Track C — 초기 설계 결함 및 표류 진단
- 반복 진화에도 성능이 정체되거나 의도 표류가 의심되면, `north_star`·`non_goals` 기준으로 자산의 초기 전제와 범위 자체를 점검해 전면 재설계·통합·은퇴를 제안한다.

## Radar 리서치 원칙

- 외부 최신 방법론 수집 시 유지보수 비용이 큰 RSS·HTML 스크래퍼를 구축하지 않는다.
- 에이전트 자율 리서치로 기존 `radar/patterns/` 카드 대비 **신규 변화(diff)와 출처 URL**만 경량 추출해 갱신하고, 실제 효용 검증은 Arena(동일 예산·holdout) 평가에 맡긴다.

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
$WALKER contract <name> --candidate challenger_b  # evals 열람 없이 계약·증거 확인
$WALKER capture <name> --input "..." --expected "..." --split dev
$WALKER radar --cli antigravity
$WALKER evolve <name> --cli antigravity --run-arena
$WALKER arena <name> --split holdout --cli antigravity
$WALKER arena <name> --split holdout --models antigravity:default,codex:default
$WALKER critic <name> --cli antigravity
$WALKER promote <name> <candidate>             # diff 미리보기 (--apply로 백업 후 반영)
$WALKER walk --cli antigravity                  # Dirty Check 기반 순회 브리핑
```

## Arena 실행 계약 (P0)

- Bare·Champion·후보·judge 모두 임시 작업 디렉터리와 인증 파일만 연결한 환경에서 실행한다. 사용자 설정·플러그인·기존 스킬 디렉터리는 연결하지 않는다. 이 격리는 컨텍스트 오염을 줄이는 조치이며 OS 전체 파일 접근 차단을 뜻하지 않는다.
- 동일 자산의 `meta.yaml`에 `budget`을 선언한다. 기본값은 `timeout_sec: 120`, `max_input_tokens: 32000`, `max_output_tokens: 4096`, `max_tool_calls: 8`, `max_model_calls: 1`, `max_output_bytes: 262144`이다. `max_model_calls`는 CLI가 보고한 완료 turn 수이며 내부 API 요청 횟수를 뜻하지 않는다.
- 시간·CLI 로그 크기는 실행 중 제한하고, 지원되는 JSONL 도구/사용량 이벤트에서 초과가 관측되면 프로세스 그룹을 종료한다. 토큰은 CLI가 사용량을 보고한 시점에 검사하므로 이미 소비한 토큰·비용의 사전 차단은 보장하지 않는다. 토큰 추정치·미제공 호출 카운터·예산 초과는 승격 불가다. Codex JSONL 및 init·assistant·result 경계를 갖춘 Claude 호환 JSONL에 turn/tool 카운터 어댑터가 있으며, 다른 형식의 누락된 카운터는 0으로 추정하지 않는다.
- judge는 매번 별도 격리 프로세스에서 실행한다. `walker.yaml`의 `judge_cli`, `judge_model`로 생성 모델과 다른 채점 모델을 선택할 수 있다. 미설정 시 동일 백엔드·모델을 사용한다. `match: exact` 케이스는 LLM 채점 없이 정확히 비교한다. judge JSON의 score는 0~100 정수, pass는 boolean, reason은 비어 있지 않은 문자열이어야 한다.
- Track B는 `candidates/challenger_b/SKILL.md`와 실제 `scripts/`, `references/` 파일을 생성한다. `walker-package.json`에 명시된 파일만 평가 환경에 복사하고 전체 파일을 해시로 묶는다. 기존 Champion의 외부 의존성도 이 manifest에 선언해야 패키지 비교에 포함된다.
- Arena는 실제 생성 산출물을 `reports/artifacts/`에 보관하고 해시를 기록한다. judge에는 산출물 사본을 읽기 전용 평가 컨텍스트로 전달한다. 별도 계약 검토자는 이 실제 산출물을 확인한 뒤 검증 기록을 작성한다.
- 패키지 승격 미리보기는 코드·참조·manifest의 diff도 포함한다. `promote --apply`는 전체 파일을 백업하고 실패 시 복구한다. 기존 점수 리포트와 검증 기록은 새 예산·패키지 해시를 포함하지 않으므로 재검증이 필요하다.
