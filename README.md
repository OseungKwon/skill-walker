# skill-walker

> don't sleep. use skill-walker.

AI 모델이 빠르게 발전할수록 사람이 수동으로 다듬어 둔 프롬프트·스킬·하네스는 자산이 아니라 부채가 된다. `skill-walker`는 **스킬·하네스·룰·에이전트 본문은 언제든 교체 가능한 소모품**으로 취급하고, **문제 정의(`meta.yaml`)와 평가셋(`evals/`)만 영구 자산**으로 축적해 지속적으로 진화·검증·은퇴시키는 개인용 프레임워크다.

## 핵심 개념

1. **본문은 교체, 평가셋은 축적**
   - `assets/<name>/meta.yaml`: 해결하려는 문제, 입출력, 제약 조건(토큰·길이 등)
   - `assets/<name>/evals/dev.yaml`: 실패 사례를 모아 개선에 쓰는 dev 평가셋
   - `assets/<name>/evals/holdout.yaml`: 최종 승격 심사에만 쓰는 holdout 평가셋(진화 에이전트 열람 금지)
2. **4파전 Arena (대수면 감지기 포함)**
   - **Champion**: 현재 운영 버전
   - **Bare**: 스킬 없이 순정 모델만 호출한 대조군. Bare가 Champion과 동점이거나 우세하면 과잉 설계·노후화로 판정하고 단순화·은퇴를 제안한다.
   - **Challenger A (Track A · 점진 개선)**: Champion과 `dev.yaml` 실패 트레이스 기반 압축·보완
   - **Challenger B (Track B · 제로베이스 재설계)**: Champion을 숨기고 `meta.yaml`과 최신 패턴 카드(`radar/patterns/`)만으로 새로 설계한 대안(예: 장황한 프롬프트 → 짧은 스크립트 + 최소 스킬)
3. **메타 자기 개선 및 안전 경계**
   - `skill-walker` 자체도 `assets/skill-walker/`에 등록되어 동일한 루프로 노후화를 점검한다.
   - `meta.yaml`의 `north_star`(핵심 의도)와 `non_goals`(금지 방향)는 불변 제약으로 고정되어 의도 표류를 막는다.
   - **진화 에이전트는 `holdout.yaml` 열람·수정과 최종 반영 권한을 절대 갖지 않는다.** 보상 해킹과 과적합을 막는 고정 경계다.

## 디렉터리 구조 (엔진 레포 · 개인 데이터 홈 분리)

```text
[엔진 레포: skill-walker]
├── walker.example.yaml             # 전역 설정 예제
├── pricing.example.yaml            # 모델별 1M 토큰 환산 단가표 예제
├── radar/
│   ├── queries.example.yaml        # 레이더 조사 주제 예제
│   └── patterns/
│       └── 2026-12-baseline.md     # 기준 패턴 카드
├── assets/
│   ├── _template/                  # 신규 자산 등록 템플릿
│   └── skill-walker/               # 메타 스킬 (자기 개선 대상)
└── scripts/
    └── walker.py                   # 번들로 전달하는 얇은 CLI shim

[개인 데이터 홈: ~/.skill-walker/]  (--home 또는 SKILL_WALKER_HOME으로 지정)
├── walker.yaml                     # 개인 CLI/모델/예산 설정
├── assets/                         # 개인 스킬·하네스·룰 메타와 dev/holdout 평가셋
├── radar/
│   ├── queries.yaml                # 레이더 조사 주제
│   ├── inbox.md                    # 수동으로 적어 두는 URL/메모 인박스
│   ├── state.json                  # 마지막 레이더 실행 기록
│   └── patterns/                   # 누적 패턴 카드
├── state.json                      # 변경 감지용 해시·최근 순회 기록
├── reports/                        # Arena 리포트 및 순회 브리핑
└── backups/                        # promote --apply 시 원본 자동 백업
```

## 빠른 시작

### 일상 운영 루프 (3줄 요약)

1. 실패 로그가 생기면 `capture --from-trace`로 `dev.yaml`에 편입하고, `walk`로 변경/노후 자산만 순회한다.
2. 후보 생성 후 `verify --from-arena`로 실제 산출물 증거를 검증 기록에 묶는다.
3. `view --open`에서 점수·동일 예산·계약 게이트·Diff를 한 화면에 확인한 뒤 `promote --apply`로 승격한다.

Python 3.10+ 표준 라이브러리만 사용하며 별도 `pip install`이 필요 없다. `assets/skill-walker/` 폴더 자체가 CLI(`scripts/walker.py`)와 기본 템플릿(`templates/`)을 내장한 **단독 배포 가능(마켓플레이스 호환) 패키지**이며, 레포 루트의 `scripts/walker.py`는 이 번들로 전달하는 얇은 shim이다.

```bash
# 새 환경 최초 1회 초기화 (~/.skill-walker/ 생성 및 agy/codex/claude 자동 감지)
python3 assets/skill-walker/scripts/walker.py setup

# 전체 상태 요약
python3 scripts/walker.py status

# 등록된 자산 목록
python3 scripts/walker.py list

# 새 스킬·하네스·룰·에이전트 등록
python3 scripts/walker.py init commit-message \
  --kind skill \
  --source ~/.agents/skills/commit-message/SKILL.md \
  --description "한국어 커밋 메시지 작성 규칙 및 워크플로우"

# 실사용 실패 사례를 dev 평가셋에 즉시 추가
python3 scripts/walker.py capture commit-message \
  --input "문서 README만 수정한 diff" \
  --expected "docs가 아니라 chore 타입을 사용하고 마침표 없는 한국어 제목 생성" \
  --reason "타입 규칙 누락 방지"

# 실패 트레이스(평문/JSON/JSONL)에서 dev 평가 케이스 초안 추출
python3 scripts/walker.py capture commit-message --from-trace fail.log --split dev --dry-run

# 계약 초안(미승인) 생성 및 독립 리뷰어 검증 기록 작성
python3 scripts/walker.py contract commit-message --init
python3 scripts/walker.py verify commit-message challenger_b --from-arena --cli antigravity

# 레이더로 최신 방법론 조사 및 패턴 카드 갱신
python3 scripts/walker.py radar --dry-run
python3 scripts/walker.py radar --cli antigravity
python3 scripts/walker.py radar --cli antigravity --topic "agent harness simplification"

# Track A(점진 개선) + Track B(제로베이스 재설계) 후보 생성 (holdout.yaml 제외)
python3 scripts/walker.py evolve writing --cli antigravity --dry-run
python3 scripts/walker.py evolve writing --cli antigravity --run-arena

# 4파전 Arena 실행 계획 확인 (드라이런)
python3 scripts/walker.py arena skill-walker --dry-run

# 실제 평가 실행 (기본 cli 엔진: antigravity, --cli codex 전환 가능)
python3 scripts/walker.py arena writing --split holdout --cli antigravity

# 크로스 모델 / 크로스 CLI 매트릭스 비교 (최고 품질 및 최고 가성비 산출)
python3 scripts/walker.py arena commit-message --split holdout --models antigravity:default,codex:default

# 2단계 프로파일 스윕: 후보를 champion,bare로 고정하고 추론 수준(@effort)만 비교
python3 scripts/walker.py arena commit-message --split holdout \
  --candidates champion,bare --models antigravity:default@low,antigravity:default@medium

# 병렬 워커 수 조절 (기본 4, SKILL_WALKER_JOBS 환경변수 가능, -j 1이면 순차)
python3 scripts/walker.py arena writing -j 8

# 승격 후보 변경 내역·점수 미리보기 (원본 변경 없음)
python3 scripts/walker.py promote writing challenger_a

# 원본 백업 후 안전 반영 (사람 최종 승인)
python3 scripts/walker.py promote writing challenger_a --apply

# Track C — 설계 진단 (holdout 케이스 제외, 집계 지표만 참고)
python3 scripts/walker.py critic coding-test-coach --cli antigravity

# 변경 감지 기반 순회 (변경·노후 자산만 실행 후 단일 브리핑 생성)
python3 scripts/walker.py walk --dry-run
python3 scripts/walker.py walk --cli antigravity
python3 scripts/walker.py walk --all --skip-radar --cli antigravity

# Arena 결과 대시보드 생성 및 브라우저 열기
python3 scripts/walker.py view --open
python3 scripts/walker.py view writing --open
```

## 후보(Challenger) 배치 규칙

자산 디렉터리 아래 `candidates/` 폴더에 파일 또는 패키지 디렉터리를 두면 `arena` 명령이 자동으로 감지해 평가 대상에 포함한다.

- `assets/<name>/candidates/challenger_a.md` — Track A(점진 개선) 단일 파일 후보
- `assets/<name>/candidates/challenger_a/` — Track A(점진 개선) 멀티파일 패키지 후보 (Champion에 `walker-package.json`이 있을 때)
- `assets/<name>/candidates/challenger_b/` — Track B(제로베이스 재설계) 멀티파일 패키지 후보 (`SKILL.md`, `scripts/`, `references/`, `walker-package.json`)

`bare` 대조군은 항상 자동으로 포함된다.

## Arena 실행 계약 (P0)

- **격리 실행**: Bare·Champion·후보·judge는 모두 임시 작업 디렉터리와 인증 파일만 연결한 환경에서 실행한다. 사용자 설정·플러그인·기존 스킬 디렉터리는 연결하지 않는다.
- **동일 예산 검증**: `meta.yaml`의 `budget`(기본: `timeout_sec: 120`, `max_input_tokens: 32000`, `max_output_tokens: 4096`, `max_tool_calls: 8`, `max_model_calls: 1`, `max_output_bytes: 262144`)을 후보별로 강제하며, 추정치·미계측 카운터·예산 초과 시 `budget_verified: false`로 승격을 차단한다.
- **독립 채점**: judge는 매번 별도 격리 프로세스에서 실행하며 `walker.yaml`의 `judge_cli`·`judge_model`로 생성 모델과 분리할 수 있다. `match: exact` 케이스는 LLM 채점 없이 결정론적으로 비교한다.
- **패키지 해시 & 산출물 증거**: 멀티파일 패키지는 `walker-package.json`에 선언된 파일 전체를 해시로 묶어 평가·diff·롤백 승격한다. 실제 생성 산출물은 `reports/artifacts/`에 해시와 함께 보관되며, 독립 검토자가 이를 근거로 `verification/<candidate>.json`을 작성한다.

## 운영 원칙 (자산 분리)

거대한 멀티스텝 에이전트를 통째로 진화시키기보다, 핵심 단계별 소형 자산으로 쪼개 `assets/`에 등록하는 쪽이 평가·압축·교체·대수면 판정에 유리하다.


## 필수 요구사항 계약과 승격 게이트 (v0.3)

`requirements.json`은 구현과 별도로 보존할 기능·시각 스타일·출력 형식을 기록한다. `init`은 미승인 계약 템플릿을 생성하며, 승인 계약이 없으면 `evolve`가 중단된다. Track A·B 모두 계약과 독립적인 참조 명세를 입력받는다.

```bash
python3 scripts/walker.py contract stack-diagram --candidate challenger_b
python3 scripts/walker.py contract stack-diagram --output contract-check.json
python3 -m unittest discover -s assets/skill-walker/tests -v
```

선언 누락은 FAIL, 실제 산출물·검토 증거가 없으면 UNVERIFIED다. 키워드 일치만으로 PASS를 부여하지 않는다. 모든 필수 항목 PASS, holdout 전체 통과, 기존 품질·압축·지연 시간 조건을 충족한 후보만 승격 검토 대상으로 추천하며 `promote --apply`에도 같은 게이트를 적용한다. 후보·계약·참조·검토 증거가 바뀌면 기존 Arena 승격 근거는 무효다. 기존 자산 및 과거 점수 전용 리포트도 이 게이트를 우회할 수 없다.

실제 산출물의 의미·시각 품질은 독립 검토자가 확인해야 한다. 로컬 검토 기록의 해시는 최신성 확인용이며 인증 수단이 아니다. 형식과 마이그레이션 절차는 [계약·증거 명세](assets/skill-walker/references/contract-format.md)를 참고한다.
