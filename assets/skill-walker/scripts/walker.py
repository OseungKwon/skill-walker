"""skill-walker CLI entry point."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

import arena_command
import review_commands
from arena_evaluation import DEFAULT_JOBS, VALID_CLIS, VALID_EFFORTS
from asset_commands import cmd_capture, cmd_discover, cmd_init, cmd_list, cmd_setup, cmd_status
from briefing import cmd_improve, cmd_view
from evolution import cmd_critic, cmd_evolve, cmd_radar
from promotion import cmd_promote
from review_commands import cmd_contract
from workflows import cmd_auto, cmd_prep, cmd_walk
from workspace import VALID_ENGINES, VALID_KINDS, VALID_SPLITS, _configure_home, resolve_home_dir


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="walker",
        description="skill-walker CLI — don't sleep. use skill-walker.",
    )
    parser.add_argument(
        "--home",
        default="",
        help="개인 데이터 홈 디렉터리 (기본: $SKILL_WALKER_HOME, ~/.skill-walker, 엔진 레포 루트 순)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_contract = sub.add_parser("contract", help="Inspect required behavior coverage/evidence without parsing eval cases")
    p_contract.add_argument("name")
    p_contract.add_argument("--candidate", default="")
    p_contract.add_argument("--output", default="", help="Save contract-check JSON")
    p_contract.add_argument("--init", action="store_true", help="Generate unapproved requirements.json draft from meta.yaml and dev.yaml")
    p_contract.add_argument("--force", action="store_true", help="Overwrite existing requirements.json when used with --init")
    p_contract.set_defaults(func=cmd_contract)

    p_verify = sub.add_parser("verify", help="Scaffold or run an isolated independent reviewer to produce verification/<candidate>.json")
    p_verify.add_argument("name", help="등록된 자산 이름")
    p_verify.add_argument("candidate", help="후보 이름 (예: challenger_a, challenger_b, champion)")
    p_verify.add_argument("--evidence", action="append", default=[], help="스테이징·해시할 증거 파일 경로 (복수 지정 가능)")
    p_verify.add_argument("--from-arena", action="store_true", help="최신 Arena 리포트의 생성 산출물(artifacts)을 자동 수집한다")
    p_verify.add_argument("--reviewer", default="", help="검토자 식별 문자열 (reviewed_by)")
    p_verify.add_argument("--cli", choices=VALID_CLIS, default="", help="격리된 독립 리뷰어 CLI (미지정 시 UNVERIFIED 스캐폴드 생성)")
    p_verify.add_argument("--model", default="", help="독립 리뷰어 CLI에 넘길 모델")
    p_verify.add_argument("--effort", choices=VALID_EFFORTS, default="", help="추론 수준 (none|minimal|low|medium|high|xhigh|max)")
    p_verify.add_argument("--dry-run", action="store_true", help="실행하지 않고 검증 계획만 보여 준다")
    p_verify.set_defaults(func=review_commands.cmd_verify)

    p_list = sub.add_parser("list", help="등록된 자산 목록을 보여 준다")
    p_list.set_defaults(func=cmd_list)

    p_status = sub.add_parser("status", help="엔진·개인 데이터 홈·패턴 카드·리포트 현황을 요약한다")
    p_status.set_defaults(func=cmd_status)

    p_init = sub.add_parser("init", help="템플릿으로 새 자산을 등록한다")
    p_init.add_argument("name", help="자산 이름 (소문자, 숫자, -, _)")
    p_init.add_argument("--kind", choices=VALID_KINDS, required=True)
    p_init.add_argument("--source", default="", help="원본 파일 경로 또는 URL")
    p_init.add_argument("--description", default="", help="자산 한 줄 설명")
    p_init.set_defaults(func=cmd_init)

    p_cap = sub.add_parser("capture", help="자산 평가셋에 케이스를 추가한다")
    p_cap.add_argument("name", help="등록된 자산 이름")
    p_cap.add_argument("--input", default="", help="작업 입력 (--from-trace 사용 시 생략 가능)")
    p_cap.add_argument("--expected", default="", help="기대 결과 (--from-trace 사용 시 생략 가능)")
    p_cap.add_argument("--from-trace", default="", help="실패 로그/JSON/JSONL 트레이스 파일에서 케이스 초안을 자동 추출한다")
    p_cap.add_argument("--cli", choices=VALID_CLIS, default="", help="--from-trace 추출에 사용할 격리 CLI (미지정 시 결정론적 휴리스틱 추출)")
    p_cap.add_argument("--model", default="", help="--from-trace CLI에 넘길 모델")
    p_cap.add_argument("--split", choices=VALID_SPLITS, default="dev")
    p_cap.add_argument("--rubric", default="", help="채점 기준 (선택)")
    p_cap.add_argument("--reason", default="", help="이 케이스를 추가한 이유")
    p_cap.add_argument("--dry-run", action="store_true", help="evals 파일을 수정하지 않고 추출 결과만 미리 본다")
    p_cap.set_defaults(func=cmd_capture)

    p_arena = sub.add_parser("arena", help="Champion·Bare·Challenger를 Arena에서 비교 평가한다")
    p_arena.add_argument("name", help="등록된 자산 이름")
    p_arena.add_argument("--split", choices=VALID_SPLITS, default="holdout")
    p_arena.add_argument("--engine", choices=VALID_ENGINES, default="", help="default_engine 대신 쓸 엔진 (cli 또는 promptfoo)")
    p_arena.add_argument("--cli", choices=VALID_CLIS, default="", help="default_cli 대신 쓸 CLI (claude, codex, antigravity)")
    p_arena.add_argument("--model", default="", help="default_model 대신 CLI에 넘길 모델")
    p_arena.add_argument("--effort", choices=VALID_EFFORTS, default="", help="추론 수준 (none|minimal|low|medium|high|xhigh|max)")
    p_arena.add_argument("--models", default="", help="매트릭스 비교 대상, 쉼표 구분 (예: antigravity:default@low,codex:default@medium)")
    p_arena.add_argument("--candidates", default="", help="평가할 후보 ID만 쉼표로 제한 (예: champion,bare)")
    p_arena.add_argument("--provider", default="", help="walker.yaml의 default_provider 대신 쓸 프로바이더")
    p_arena.add_argument("--jobs", "-j", type=int, default=0, help=f"생성·채점 병렬 워커 수 (기본 {DEFAULT_JOBS}, 환경변수 SKILL_WALKER_JOBS, 1이면 순차)")
    p_arena.add_argument("--no-cache", action="store_true", help="콘텐츠 해시 캐시를 우회해 새로 생성·채점한다")
    p_arena.add_argument("--dry-run", action="store_true", help="실행하지 않고 계획만 보여 준다")
    p_arena.set_defaults(func=arena_command.cmd_arena)

    p_radar = sub.add_parser("radar", help="에이전트로 최신 방법론을 조사해 패턴 카드를 갱신한다")
    p_radar.add_argument("--cli", choices=VALID_CLIS, default="", help="default_cli 대신 쓸 CLI")
    p_radar.add_argument("--model", default="", help="default_model 대신 CLI에 넘길 모델")
    p_radar.add_argument("--effort", choices=VALID_EFFORTS, default="", help="추론 수준 (none|minimal|low|medium|high|xhigh|max)")
    p_radar.add_argument("--topic", default="", help="이번 실행에만 추가할 조사 주제")
    p_radar.add_argument("--dry-run", action="store_true", help="CLI를 호출하지 않고 조사 계획만 보여 준다")
    p_radar.set_defaults(func=cmd_radar)

    p_evolve = sub.add_parser("evolve", help="Track A·B 후보를 생성한다 (holdout 평가셋 제외)")
    p_evolve.add_argument("name", help="등록된 자산 이름")
    p_evolve.add_argument("--tracks", default="a,b", help="생성할 Track: a, b, a,b")
    p_evolve.add_argument("--cli", choices=VALID_CLIS, default="", help="default_cli 대신 쓸 CLI")
    p_evolve.add_argument("--model", default="", help="default_model 대신 CLI에 넘길 모델")
    p_evolve.add_argument("--effort", choices=VALID_EFFORTS, default="", help="추론 수준 (none|minimal|low|medium|high|xhigh|max)")
    p_evolve.add_argument("--run-arena", action="store_true", help="후보 생성 직후 holdout Arena를 실행한다")
    p_evolve.add_argument("--archive-existing", action="store_true", help="기존 패키지 후보가 있으면 candidates/_archive/로 이동한 뒤 재생성한다")
    p_evolve.add_argument("--dry-run", action="store_true", help="후보를 만들지 않고 계획만 보여 준다")
    p_evolve.set_defaults(func=cmd_evolve)

    p_promote = sub.add_parser("promote", help="후보의 변경 내역을 미리 보거나 백업 후 Champion에 반영한다")
    p_promote.add_argument("name", help="등록된 자산 이름")
    p_promote.add_argument("candidate", help="후보 이름 (예: challenger_a)")
    p_promote.add_argument("--mode", choices=("fast", "strict"), default="", help="승격 게이트 모드 (기본: meta.yaml의 mode 또는 strict)")
    p_promote.add_argument("--apply", action="store_true", help="Champion을 백업하고 후보를 반영한다")
    p_promote.add_argument("--full-diff", action="store_true", help="변경 내역 전체를 보여 준다")
    p_promote.set_defaults(func=cmd_promote)

    p_auto = sub.add_parser("auto", help="evolve → holdout Arena → 자동 검증(verify) → 최종 요약 1장을 한 번에 실행한다")
    p_auto.add_argument("name", help="등록된 자산 이름")
    p_auto.add_argument("--mode", choices=("fast", "strict"), default="", help="게이트 모드 (기본: meta.yaml의 mode 또는 fast)")
    p_auto.add_argument("--tracks", default="a,b", help="진화할 Track: a, b, a,b")
    p_auto.add_argument("--cli", choices=VALID_CLIS, default="", help="default_cli 대신 쓸 CLI")
    p_auto.add_argument("--model", default="", help="default_model 대신 CLI에 넘길 모델")
    p_auto.add_argument("--effort", choices=VALID_EFFORTS, default="", help="추론 수준 (none|minimal|low|medium|high|xhigh|max)")
    p_auto.add_argument("--skip-evolve", action="store_true", help="기존 후보를 그대로 쓰고 Arena부터 실행한다")
    p_auto.add_argument("--skip-verify", action="store_true", help="자동 dev 증거 수집 및 verify 단계를 건너뛴다")
    p_auto.add_argument("--dry-run", action="store_true", help="실행하지 않고 계획만 보여 준다")
    p_auto.set_defaults(func=cmd_auto)

    p_prep = sub.add_parser("prep", help="평가 전 사전 정리: 스텁 본문 동기화, 미작성 템플릿 케이스 제거, 규칙 승인 상태 점검")
    p_prep.add_argument("name", help="등록된 자산 이름")
    p_prep.set_defaults(func=cmd_prep)

    p_improve = sub.add_parser("improve", help="최신 Arena 결과로 '무엇이 개선됐는지' 케이스별 리포트를 만든다")
    p_improve.add_argument("name", help="등록된 자산 이름")
    p_improve.add_argument("candidate", nargs="?", default="", help="비교할 후보 (기본: 첫 challenger)")
    p_improve.add_argument("--split", choices=("dev", "holdout"), default="holdout")
    p_improve.add_argument("--cli", choices=VALID_CLIS, default="")
    p_improve.set_defaults(func=cmd_improve)

    p_critic = sub.add_parser("critic", help="Track C 설계 진단을 실행한다 (holdout 케이스 제외)")
    p_critic.add_argument("name", help="등록된 자산 이름")
    p_critic.add_argument("--cli", choices=VALID_CLIS, default="", help="default_cli 대신 쓸 CLI")
    p_critic.add_argument("--model", default="", help="default_model 대신 CLI에 넘길 모델")
    p_critic.add_argument("--effort", choices=VALID_EFFORTS, default="", help="추론 수준 (none|minimal|low|medium|high|xhigh|max)")
    p_critic.add_argument("--dry-run", action="store_true", help="CLI를 호출하지 않고 계획만 보여 준다")
    p_critic.set_defaults(func=cmd_critic)

    p_setup = sub.add_parser("setup", help="기본 설정으로 ~/.skill-walker/(또는 --home)를 초기화한다")
    p_setup.add_argument("--force", action="store_true", help="기존 설정·템플릿 파일을 덮어쓴다")
    p_setup.set_defaults(func=cmd_setup)

    p_walk = sub.add_parser("walk", help="변경 감지로 고른 자산에 레이더·진화·Arena를 돌리고 브리핑 1개를 만든다")
    p_walk.add_argument("--all", action="store_true", help="변경 감지 없이 모든 자산을 순회한다")
    p_walk.add_argument("--no-discover", action="store_true", help="로컬 스킬 폴더 자동 스캔·편입을 건너뛴다")
    p_walk.add_argument("--skip-radar", action="store_true", help="레이더 단계를 건너뛴다")
    p_walk.add_argument("--arena-only", action="store_true", help="진화 없이 holdout Arena만 실행한다")
    p_walk.add_argument("--tracks", default="a,b", help="진화할 Track: a, b, a,b")
    p_walk.add_argument("--cli", choices=VALID_CLIS, default="", help="default_cli 대신 쓸 CLI")
    p_walk.add_argument("--model", default="", help="default_model 대신 CLI에 넘길 모델")
    p_walk.add_argument("--effort", choices=VALID_EFFORTS, default="", help="추론 수준 (none|minimal|low|medium|high|xhigh|max)")
    p_walk.add_argument("--stale-days", type=int, default=0, help="walker.yaml의 stale_days 대신 쓸 값")
    p_walk.add_argument("--dry-run", action="store_true", help="실행하지 않고 변경 감지 결과만 보여 준다")
    p_walk.set_defaults(func=cmd_walk)

    p_discover = sub.add_parser("discover", help="로컬 스킬 폴더를 자동 스캔해 미등록 스킬·트리거 충돌·컨텍스트 비대화를 진단한다")
    p_discover.add_argument("--register", action="store_true", help="미등록 로컬 스킬을 자동으로 자산 등록한다")
    p_discover.add_argument("--path", dest="paths", action="append", default=[], help="스캔할 스킬 디렉터리 (복수 지정 가능)")
    p_discover.add_argument("--json", dest="json_out", action="store_true", help="진단 결과를 JSON으로 출력한다")
    p_discover.add_argument("--dry-run", action="store_true", help="--register와 함께 사용 시 편입 예정 목록만 미리 본다")
    p_discover.set_defaults(func=cmd_discover)

    p_view = sub.add_parser("view", help="운영 브리핑(BRIEFING.md)과 자산별 상세 Markdown 리포트를 생성한다")
    p_view.add_argument("name", nargs="?", default="", help="특정 자산 상세 리포트를 지정할 때 자산 이름")
    p_view.add_argument("--print", dest="print_md", action="store_true", help="생성한 Markdown 본문을 터미널에 바로 출력한다")
    p_view.add_argument("--open", action="store_true", help="생성한 Markdown 파일을 기본 앱으로 연다")
    p_view.add_argument("--output", default="", help="브리핑 출력 Markdown 파일 경로 (기본: reports/BRIEFING.md)")
    p_view.set_defaults(func=cmd_view)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    _configure_home(resolve_home_dir(args.home))
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
