"""efcli: 엔드필드 공장 도구 진입점.

  efcli rates    목표 PPM → 설비 대수·유량·전력·지역 상한 (python -m endfield_factory.cli rates --help)
  efcli layout   request.json [-o layout.json]   자동 배치(검증 통과한 것만 결과)
                 rates.json --from-rates [--region 지역]   rates --json 결과에서 바로 배치
  efcli validate layout.json         배치 검증(오류가 있으면 종료 코드 1)
  efcli render   layout.json [-o 접두어]  SVG·좌표표·건설 순서
  efcli export-ip layout.json [-o out.json] [--test-fixtures]  IndustrialPlanner 청사진 JSON
"""
from __future__ import annotations

import sys

COMMANDS = ("rates", "layout", "validate", "render", "export-ip")


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd, rest = argv[0], argv[1:]
    if cmd == "rates":
        from .rates import main as m
    elif cmd == "layout":
        from .layout import main as m
    elif cmd == "validate":
        from .validate import main as m
    elif cmd == "render":
        from .render import main as m
    elif cmd == "export-ip":
        from .export_ip import main as m
    else:
        print(f"알 수 없는 명령: {cmd} (지원: {', '.join(COMMANDS)})", file=sys.stderr)
        return 2
    return m(rest) or 0


if __name__ == "__main__":
    raise SystemExit(main())
