"""efcli: 엔드필드 공장 도구 진입점. 1단계는 rates 만 제공한다(validate·render 는 후속)."""
from __future__ import annotations

import sys


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        print("사용: efcli rates [옵션]   (python -m endfield_factory.cli rates --help)")
        return 0
    cmd, rest = argv[0], argv[1:]
    if cmd == "rates":
        from .rates import main as rates_main
        return rates_main(rest)
    print(f"알 수 없는 명령: {cmd} (지원: rates)", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
