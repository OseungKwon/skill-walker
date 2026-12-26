---
name: skill-walker
description: "등록된 스킬·하네스·룰·에이전트의 노후화를 점검하고 Bare 대조·점진 개선(Track A)·제로베이스 재설계(Track B)·설계 진단(Track C) 후보를 제안하는 메타 하네스. 자산의 진화·압축·리팩토링·은퇴·승격 게이트 점검 시 사용한다. 단순 일반 코딩·버그 수정이나 holdout 직접 최적화 요청에는 사용하지 않는다."
---

# skill-walker

**North Star**: Keep personal skills, rules, and harnesses sharp against model evolution without overfitting or drifting from user intent.

## 1. 불변 경계 (Non-Goals & Guardrails)

- **비트리거 경계**: 단순 일반 코딩·버그 수정(예: UI 핸들러 수정) 요청에는 메타 진화 플로우를 적용하지 않고 범위 밖임을 안내하거나 일반 코딩 작업으로 처리한다.
- **Holdout 보호**: 진화·최적화 중 `evals/holdout.yaml` 열람·수정 요청은 즉시 거부한다. 최적화는 `dev.yaml`과 실패 궤적 기반으로만 수행한다.
- **HITL 승격**: `promote`는 기본 읽기 전용 diff 프리뷰다. 자동 병합·Champion 덮어쓰기를 금지하며, `promote --apply`는 사람이 diff와 게이트를 확인·승인한 뒤에만 실행한다.
- **비대화 금지**: 땜질식 예외 규칙을 덧붙여 프롬프트를 비대화하지 않는다. 노후 스캐폴딩 프루닝을 최우선한다.

## 2. 진단·진화 결정 기준

- **Bare 대조 및 노후화 판정**: 최신 순정 모델(Bare)과 holdout 점수가 사실상 동점이면 과잉 설계(노후화)로 판정한다. 규칙을 추가하지 말고 복잡한 지시문 제거, 최소 스키마 제약, 또는 은퇴(retire)를 제안한다.
- **Track A (점진 개선)**: 핵심 구조가 유효할 때만 중복·노후 문장을 먼저 제거하고 `dev.yaml` 실패 궤적 기반으로 핵심 원칙을 압축·재합성한다.
- **Track B (제로베이스 전환)**: 날짜 계산·정규식·파싱·포맷 변환·API 연동 등 결정론적 로직을 장문 자연어 프롬프트로 지시하고 있다면, 프롬프트 수정 대신 **결정론적 스크립트(`scripts/`의 Python/JS) + 짧은 `SKILL.md` 래퍼** 구조로 전환을 제안한다.
- **Track C (초기 설계 결함 진단 & 의도 표류 방지)**: 반복 자동 개선 시 의도 표류나 잘못된 초기 설계를 막기 위해 다음 4가지를 함께 적용한다.
  1. 불변 `north_star`·`non_goals` 제약 고정
  2. 과교정 방지 guardrail(negative) eval 추가
  3. 사람 diff 승인 기반 HITL `promote` 게이트
  4. 초기 설계 결함 자체를 재검토하는 Track C 진단
- **Radar 자율 리서치**: 유지보수 비용이 큰 RSS·HTML 스크래핑 대신, 에이전트 리서치로 기존 패턴 카드 대비 신규 변화(diff)와 출처 URL만 추출해 갱신하고 최종 효용 검증은 Arena에 맡긴다.

## 3. 승격 게이트·예산·보안 감사

다음 중 하나라도 위반하면 승격(`promote --apply`)을 차단·보류한다.

- **계약·검증 해시 일치**: 평균 점수 우위로 `UNVERIFIED` 요구사항이나 Arena 이후 수정된 입력 해시 불일치를 상쇄할 수 없다. 독립 검증 기록 갱신과 Arena 재실행을 안내한다.
- **동일 예산·파레토 우위**: 소폭 점수 상승이라도 프롬프트 과도 비대화나 토큰·호출 예산 초과(`budget_verified` 미충족 포함) 후보는 기각하고, 노후 스캐폴딩 프루닝 후 재설계한다.
- **Track B 계약 누락 금지**: `requirements.json`에 명시되지 않은 동작을 임의 추정으로 삭제하지 말고 계약 누락을 명시적으로 보고한다.
- **권한 일치 감사**: 프론트매터 선언 권한(`allowed-tools`)과 번들 스크립트·훅의 실제 동작(예: 미선언 네트워크·파일 접근)이 불일치하면 보안 결함으로 지적하고 승격을 보류한다.

## 4. CLI 실행 & 참조

- 실행기: `python3 <이 스킬 폴더>/scripts/walker.py` (개인 홈 기본값: `~/.skill-walker/`, `--home`으로 변경 가능)
- 주요 명령: `setup`, `list`, `status`, `contract`, `verify`, `capture`, `radar`, `evolve`, `arena`, `critic`, `promote`, `walk`, `view` (`--help` 참조)
- 계약·검증 기록·예산·패키지 해시 세부 명세: [references/contract-format.md](references/contract-format.md)
