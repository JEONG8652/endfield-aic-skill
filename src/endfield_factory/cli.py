"""efcli: 엔드필드 공장 도구 진입점.

계산
  efcli rates    목표 PPM → 설비 대수·유량·전력·지역 상한 (efcli rates --help)
배치(AI가 배치안을 쓰고 검증기로 고치며 반복)
  efcli validate layout.json [--json]    오류(칸·고치는 방법 포함)와 점수(cost, 낮을수록 좋음)
  efcli ports    layout.json [--uid U]   설비 포트: 줄이 시작/끝나야 할 칸과 방향, 연결 여부
  efcli route    layout.json --from A --to B [--lane] [--item 품목 --add]   벨트·파이프 경로 찾기
  efcli poles    layout.json [--add]     전력 기둥 자리 제안
  efcli split    layout.json --from U:k --to A:k=6 --to B:k=54 --to C:k   한 출력의 흐름을 분류기·컨트롤 포트로 나눠 배선
  efcli insert   layout.json --line ID --rate 6 [--near end|start]   줄의 직선 칸에 컨트롤 포트 끼우기
  efcli draft    request.json [-o layout.json]   (선택) 자동 초안. rates.json --from-rates 도 가능
보기
  efcli guide    layout.json [-o x.html]  게임에서 따라 짓는 단계별 건설 안내서(HTML 한 파일)
  efcli render   layout.json [-o 접두어]  SVG·좌표표·건설 순서(Markdown)
"""
from __future__ import annotations

import sys

COMMANDS = ("rates", "validate", "ports", "route", "poles", "split", "insert", "draft", "guide", "render")


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd, rest = argv[0], argv[1:]
    if cmd == "rates":
        from .rates import main as m
    elif cmd in ("draft", "layout"):
        from .layout import main as m
    elif cmd == "validate":
        from .validate import main as m
    elif cmd == "ports":
        from .helpers import main_ports as m
    elif cmd == "route":
        from .helpers import main_route as m
    elif cmd == "poles":
        from .helpers import main_poles as m
    elif cmd == "split":
        from .helpers import main_split as m
    elif cmd == "insert":
        from .helpers import main_insert as m
    elif cmd == "guide":
        from .guide import main as m
    elif cmd == "render":
        from .render import main as m
    else:
        print(f"알 수 없는 명령: {cmd} (지원: {', '.join(COMMANDS)})", file=sys.stderr)
        return 2
    return m(rest) or 0


if __name__ == "__main__":
    raise SystemExit(main())
