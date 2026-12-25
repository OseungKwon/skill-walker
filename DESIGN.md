# DESIGN.md — Linear-Inspired Dashboard Spec

`skill-walker` 로컬 HTML 대시보드(`scripts/dashboard.py`)에 적용하는 디자인 토큰과 레이아웃 기준이다.
Linear의 다크 퍼스트 정밀도, 표면 계층(Surface Ladder), 헤어라인 보더, 단일 액센트 원칙을 따른다.

## 1. 핵심 원칙

- **Surface Ladder로 위계를 표현한다**: 무거운 그림자나 화려한 그라데이션 대신 거의 검은색(`#08090a`)에서 단계적으로 밝아지는 표면으로 영역을 구분한다.
- **Hairline Border로 경계를 긋는다**: `1px` 저대비 보더(`rgba(255, 255, 255, 0.06)` / `#23252a`)로 조밀한 정보 밀도에서도 시각적 노이즈를 억제한다.
- **단일 액센트(`#5e6ad2`)**: 브랜드·주요 CTA·활성 탭에만 Linear Indigo를 사용하고, 상태 표시는 의미론적 색상(녹색/황색/적색)으로 제한한다.
- **평가자 우선 정보 구조**: 첫 화면에서 결론(승격/유지/대수면 경보)과 핵심 KPI 3개(품질, 압축률, 대수면 방어력)를 먼저 보여주고, 상세 근거는 3개 워크스페이스 탭(`요약` · `케이스 비교` · `규칙 Diff`)으로 분리한다.

## 2. Color Tokens (Dark First)

### Surfaces
| Token | Dark | Light | 용도 |
| :--- | :--- | :--- | :--- |
| `--bg-0` | `#08090a` | `#f7f8fa` | 메인 캔버스 바닥 |
| `--bg-1` | `#0f1011` | `#ffffff` | 사이드바 / 상단 바 |
| `--bg-2` | `#141516` | `#ffffff` | KPI 카드 / 패널 / 표 |
| `--bg-3` | `#1c1c1f` | `#f2f3f5` | 코드 블록 / 강조 표면 |
| `--bg-hover` | `#28282c` | `#e9ebef` | 행·버튼 호버 |

### Borders
| Token | Dark | Light |
| :--- | :--- | :--- |
| `--border-subtle` | `rgba(255, 255, 255, 0.06)` | `rgba(15, 23, 42, 0.08)` |
| `--border-primary` | `#23252a` | `#e2e5ea` |
| `--border-secondary` | `#34343a` | `#cbd2da` |

### Text Hierarchy
| Token | Dark | Light |
| :--- | :--- | :--- |
| `--text-primary` | `#f7f8f8` | `#111318` |
| `--text-secondary` | `#d0d6e0` | `#374151` |
| `--text-tertiary` | `#8a8f98` | `#5f6672` |
| `--text-quaternary` | `#62666d` | `#8b929e` |

### Brand & Semantic
| Token | Value | 용도 |
| :--- | :--- | :--- |
| `--accent` | `#5e6ad2` | 주요 CTA / 활성 탭 / 포커스 링 |
| `--accent-hover` | `#7170ff` | 주요 버튼 호버 |
| `--success` | `#4cb782` | PASS / `PROMOTE` / `CHAMPION EFFECTIVE` |
| `--warning` | `#f2994a` | `SLEEP-TEST WARNING` / 주의 |
| `--danger` | `#eb5757` | FAIL / 삭제 라인 |

## 3. Typography & Spacing

- **Sans**: `"Inter Variable", "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", "Apple SD Gothic Neo", "Noto Sans KR", sans-serif`
- **OpenType**: `font-feature-settings: "cv01", "ss03";`
- **Mono**: `ui-monospace, SFMono-Regular, "Berkeley Mono", Menlo, monospace`
- **Numbers**: `font-variant-numeric: tabular-nums;` (점수·지연시간·규칙 크기 정렬)
- **Heading Tracking**: `-0.02em` (Display/H1), `-0.01em` (H2/KPI)
- **Spacing Grid**: `4px` 기준 (`4 / 8 / 12 / 16 / 20 / 24 / 32px`)
- **Radius**: `4px`(배지/태그), `6px`(버튼/인풋), `8px`(카드/패널), `10px`(주요 컨테이너)
