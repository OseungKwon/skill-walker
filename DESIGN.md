# DESIGN.md — 대시보드 설계 명세

`skill-walker` 로컬 HTML 대시보드(`assets/skill-walker/scripts/dashboard.py`, 루트 `scripts/dashboard.py`는 전달용 shim)에 적용하는 정보 구조, 디자인 토큰, 레이아웃 기준이다.
일반 SaaS 어드민 템플릿(고정 사이드바 + KPI 카드 4개 + 탭 전환)을 버리고, **생존 지도**와 **판결문** 2단계 흐름으로 사람 검토(HITL) 의사결정을 단축한다.

## 1. 정보 구조 (2단계 흐름)

1. **생존 지도 (`#map`)**
   - 등록된 모든 자산(`assets/`)의 상태를 긴급도별 레인(`지금 결정 필요` · `설계 점검 · 평가셋 보강` · `안정 운영 중`)으로 분류해 한눈에 보여 준다.
   - 각 카드에 `Bare → Champion` 미니 점수 차 바(Arena 미실행 시 규칙 길이 대비 `max_lines`), `dev`/`holdout` 커버리지, 핵심 판정 사유를 담는다.
2. **판결문 (`#asset/<name>`)**
   - 탭 전환 없이 위에서 아래로 읽고 승인하는 단일 스크롤 상세 화면이다.
   - 순서: **판정 요약 및 `north_star`·`non_goals`** → **Bare 대비 점수 및 규칙 길이** → **결정적 케이스 비교(동점 케이스는 `<details>` 접힘)** → **규칙 변경 내역(섹션 압축률 + 전체 변경 내역 `<details>`)** → **Track C 설계 진단 / 평가셋 상태** → **하단 고정 액션 바(권장 명령 원클릭 복사)**.

## 2. 디자인 원칙

- **Compact Frame**: 상단 바 `48px`, 하단 액션 바 `52px`로 콘텐츠 영역을 최대한 확보한다.
- **핵심 신호 우선 노출**: 승패가 갈렸거나 실패한 케이스만 기본 노출하고, 동점 통과 케이스·전체 변경 내역·금지 방향 목록은 네이티브 `<details>`/`<summary>`로 접어 노이즈를 줄인다.
- **다크 우선 및 라이트 웜 스톤 테마**: `<meta name="color-scheme" content="dark light">`를 선언하고, 다크(딥 잉크)와 라이트(웜 스톤) 테마 모두 동일한 의미론적 토큰을 사용한다.
- **의미론적 상태 색**: 장식용 그라데이션 대신 행동 상태로 색상을 제한한다(`promote` 녹색, `sleep` 황색, `critic` 보라, `blind_spot` 슬레이트, `healthy` 인디고).

## 3. Color Tokens

| Token | Dark (Default) | Light | 용도 |
| :--- | :--- | :--- | :--- |
| `--bg-0` | `#0a0b0d` | `#f8f7f4` | 메인 캔버스 바닥 |
| `--bg-1` | `#111317` | `#ffffff` | 상/하단 바, 내부 표면 |
| `--bg-2` | `#161920` | `#ffffff` | 카드, 섹션 패널 |
| `--bg-3` | `#1d212b` | `#f1f0ec` | 강조 헤더, 트랙 바닥 |
| `--border-primary` | `#252a35` | `#e2e0d8` | 기본 1px 보더 |
| `--text-primary` | `#f3f4f6` | `#14161a` | 제목, 본문 핵심 |
| `--text-secondary` | `#cbd2dc` | `#374151` | 보조 본문 |
| `--text-tertiary` | `#8d96a5` | `#5d6470` | 메타 정보, 힌트 |
| `--accent` | `#6c7bff` | `#4f46e5` | 주요 CTA, 활성 필터, Champion |
| `--promote` | `#34d399` | `#047857` | 승격 추천 / PASS / 압축 |
| `--sleep` | `#fbbf24` | `#b45309` | 대수면 경보 / 주의 / 동점 |
| `--critic` | `#a78bfa` | `#6d28d9` | Track C 설계 진단 |
| `--blind` | `#94a3b8` | `#475569` | 평가셋 공백 / 미실행 |
| `--danger` | `#f87171` | `#b91c1c` | FAIL / 삭제 |

## 4. Typography & Motion

- **Sans**: `"Inter Variable", "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", "Apple SD Gothic Neo", "Noto Sans KR", sans-serif`
- **Mono**: `ui-monospace, SFMono-Regular, "Berkeley Mono", Menlo, monospace` (`tabular-nums`)
- **Disclosure Motion**: `summary::before` 셰브론 회전 및 `details::details-content` 높이 전환은 `@media (prefers-reduced-motion: no-preference)` 안에서만 적용하며, 미지원 브라우저에서는 즉시 열리고 닫히는 점진적 향상으로 동작한다.
