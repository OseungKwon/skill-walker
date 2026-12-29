# Changelog

이 프로젝트의 주요 변경 사항을 버전별로 기록합니다.

## [0.6.1] - 2026-12-29

### 추가
- 변경 근거 표시와 스크립트 실실행 점검 추가 및 승인 화면 어투 통일
- 수정안 A·B 배치 기준표와 radar 패턴 카드 주입 추가

## [0.6.0] - 2026-12-28

### 추가
- 무손실 대체 4중 게이트와 벤치마크 연동 개선 플로우 추가
- 빈 원본·소수 케이스 오판 방지와 복잡도 기반 추천 추가

### 성능·개선
- 테스트: 결정론적 MV3·커밋 벤치마크 스위트와 병렬 실행기 추가

### 문서
- v0.6 무손실 대체 파이프라인 구조도와 README 갱신
- README 빠른 시작과 핵심 명령 안내 간소화
- 영문 README의 대수면 이론 표기를 Big Sleep Theory로 수정
- README에 대수면 이론 설명 복원 및 비공개 레포 OIDC 배포 대응

## [0.5.3] - 2026-12-27

### 추가
- 로컬 개발용 install --link 심볼릭 링크 모드 추가 및 릴리스 스모크 테스트 수정

## [0.5.2] - 2026-12-27

### 수정
- 릴리스 스모크 테스트의 tarball 파일명 파싱 오류 수정 및 README 빠른 설치 추가

## [0.5.1] - 2026-12-27

### 추가
- 에이전트 통합 설치(install/uninstall) 및 Claude Code 플러그인 매니페스트 추가

### 문서
- README, CI 예시 및 아키텍처 구조도를 v0.5 기준으로 갱신

## [0.5.0] - 2026-12-27

### 추가
- TypeScript v2 전환, 데스크탑 앱 대응 어댑터 및 수면 진단 도입
- doctor 명령, discover --ci 게이트, 탐색 경로 확장 및 CLI 출력 영문 통일
- default_cli auto 호스트 자동 감지 및 CLI 결정 로직 통일
- 브리핑에 절감 효과 요약과 최근 로컬 사용량 집계 추가
- 스킬 평가 실행기를 분리하고 승격 판단 재사용
- 포트폴리오 진단과 prep·improve 명령 추가
- auto 단일 파이프라인과 fast/strict 승격 모드 분리
- agy 공식 플래그 격리 실행 및 스킬 필요성 안내 개선
- agy stream-json 파싱과 critic 비격리 실행 지원
- radar 품질 검증과 자산별 패턴 필터링 추가
- 추론 수준(--effort, @effort) 및 Arena 후보 필터(--candidates) 추가
- holdout 건강도 표시, Track A 패키지 진화 및 README v0.4 동기화
- 계약 초안·독립 검증·트레이스 캡처 및 대시보드 P0 게이트 연동
- 동작 계약, 프로모션 게이트 및 패키지 예산 검증 추가
- bare 전역 스킬 완전 격리 및 다중 모델 매트릭스(--models) Arena 추가
- 마켓플레이스 단독 배포 가능하도록 스킬 번들 자립화 및 setup 명령 추가
- skill-walker 메타 스킬을 v0.2.0(challenger_a)으로 승격
- 대시보드에 실행 모델 정보 표시 및 기존 리포트 자동 보강
- 대시보드에 추정 비용 지표 추가 및 점수표 풀폭 레이아웃 개선
- CLI별 토큰 수집 및 pricing.yaml 기반 환산 비용 지표 추가
- 대시보드 케이스 상세에 입력(input)과 기대 기준(expected) 표시 추가
- 초기 설계 결함 진단용 Track C(critic) 명령 추가
- --model 지정 및 속도(latency) 회귀를 반영한 승격 판정 추가
- 로컬 HTML 대시보드 생성 명령(walker view) 추가
- radar 조사 기준을 실전 GitHub·공식·연구 3축으로 균형화
- 개인 데이터 홈 분리, 자율 radar 및 Dirty-Check walk 추가
- 의도 표류 방지(north_star) 체크 및 promote 명령 추가
- 승격 판정과 리포트에 규칙 파일 크기(RULE CHARS) 반영
- radar 패턴 수집 및 Track A/B evolve 명령 추가
- API 키 없이 로컬 AI CLI로 Arena 실행 및 채점 지원
- arena 동적 Promptfoo 설정 생성 및 외부 source_path 지원
- skill-walker 초기 스캐폴딩 및 CLI 구축

### 수정
- 릴리스 사전 검사에서 추적되지 않은 파일은 무시하도록 변경
- 심볼릭 링크 경로에서 번들 파일 검증이 실패하는 오류 수정
- 호스트 위임 finalize·evolve 지원 및 기존 파이프라인 누락 항목 보완
- auto 실행 시 dev 증빙 파일 생성과 독립 검증 CLI 전달 복원
- 채팅 세션에서 host 위임 우선 선택 및 대조 용어 명확화
- 부분 Arena 실행 시 champion 누락 KeyError 수정
- evolve 프리플라이트 요약 추가 및 단일 SKILL 패키지 No-Tools 유지
- 네이밍 정리 커밋에서 누락된 stream-json 사용량 집계 복원
- Claude·Antigravity Arena 사용량 집계
- 최신 radar 패턴 카드 선택 시 날짜 파일을 baseline보다 우선 정렬
- YAML 인라인 주석 파싱 시 따옴표 밖 주석 제거
- bare 대조군 격리 실행 및 CLI별 리포트 분리

### 성능·개선
- Batch Judge, 파이프라인 병렬화, 로그 증분 캐시 및 일괄 제출 도입
- 생성이 끝난 케이스부터 배치 채점을 병렬 실행하도록 개선
- skill-walker SKILL.md를 challenger_b로 압축 승격
- Arena 병렬화·캐시·Batch Judge·No-Tools 모드 추가
- Arena 생성·채점 호출을 병렬 실행하도록 변경
- radar를 RSS·스크래핑 없이 순수 에이전트 리서치 방식으로 단순화
- gemini CLI 백엔드를 antigravity(agy)로 교체

### 문서
- SKILL.md와 README.ko.md를 Node 22+ v2 기준으로 갱신
- 영문 README와 한국어 README.ko 분리 및 CI 워크플로 예시 추가
- README 도입부를 대수면 이론 기반으로 재작성
- SKILL.md와 README에 사람 개입 자동화 규칙 반영

### 기타
- npm 배포, 플러그인 래퍼 및 CI/CD 릴리스 자동화 구축
- 캐시와 실행 이력 디렉터리 gitignore 추가
- README 최신 기능과 아키텍처 구조도 반영
- skill-walker challenger_b 검증 기록과 dev 증거 추가
- radar 템플릿 동기화 및 skill-walker 계약·dev 평가셋 갱신
- 프로젝트 전반의 네이밍·언어·말투 통일
- 대시보드를 생존 지도와 1페이지 판결문 2단계 구조로 개편
- skill-walker SKILL.md에 에이전트 직접 호출용 CLI 실행 경로 추가
- Linear 디자인 시스템 반영 및 평가자 중심 대시보드 구조 개편
- official radar 쿼리에 xAI Grok 가이드 추가
- skill-walker 자체 dev eval에 의도 표류 방지와 자율 리서치 기준 추가
- 도구 레포에서 개인 자산 제거 및 예제 설정 파일로 정리
- 자산 meta.yaml에 north_star·non_goals와 writing guardrail eval 추가
- writing holdout 평가셋에 문체 세부 규칙 케이스 3개 추가
- commit-message와 writing 자산을 레지스트리에 등록
