"""엔드필드 공장 MCP 서버(stdio, 표준 라이브러리만 사용).

efcli 명령을 MCP 도구로 내보낸다: rates, validate, ports, route, poles, draft, guide, render.
각 도구는 efcli 와 같은 함수를 같은 인자로 실행하고, 화면 출력과 종료 코드를 그대로 돌려준다.

  python -m endfield_factory.mcp_server        # stdin/stdout 으로 JSON-RPC 2.0(줄 단위)

경로 인자는 절대 경로를 권한다. 상대 경로는 CLAUDE_PROJECT_DIR(있으면) 또는 현재 폴더 기준이다.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import traceback
from pathlib import Path

SERVER_NAME = "endfield-factory"
SERVER_VERSION = "0.7.0"
PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")

_S = {"type": "string"}
_B = {"type": "boolean"}
_N = {"type": "number"}
_LIST = {"type": "array", "items": {"type": "string"}}
_LAYOUT = {"type": "string", "description": "layout.json 경로(절대 경로 권장)"}


def _tool(name, desc, props, required=()):
    return {"name": name, "description": desc,
            "inputSchema": {"type": "object", "properties": props, "required": list(required),
                            "additionalProperties": False}}


TOOLS = [
    _tool("rates",
          "목표 PPM → 설비 대수·가동률·줄 수·전력·지역 채취 상한. 숫자는 반드시 이 결과를 인용한다.",
          {"region": {"type": "string", "enum": ["무릉", "4번 협곡"], "description": "기본 무릉"},
           "target": {**_LIST, "description": "'품목=PPM' 하한 목록"},
           "maximize": {**_LIST, "description": "'품목=가중치' 상한 안에서 최대화"},
           "supply": {**_LIST, "description": "'품목=PPM' 외부 공급"},
           "forbid": {**_LIST, "description": "쓰지 않을 레시피 id 또는 설비 이름"},
           "no_split_forge": {**_B, "description": "일반 명회로로 계산(분화 명회로를 놓을 수 없을 때)"},
           "no_power_balance": {**_B, "description": "참고용: 전력 자급을 수지에 넣지 않음"},
           "json": {**_B, "description": "JSON 으로 출력"},
           "save_json": {**_S, "description": "JSON 결과를 이 경로에 저장(draft from_rates 입력용)"}}),
    _tool("validate",
          "layout.json 검증: 오류·경고(문제 칸과 '→ 고치는 방법'), 층 비교(오류 → 목표 미달 → 규칙 감점 → 면적 → 줄 칸 → 다리·기둥), "
          "효율(하한 대비 배율·활용률), 고칠 곳 목록과 글자 지도, 참고 점수 cost. prev 를 주면 이전 시도와 비교. 통과해야만 결과로 낸다.",
          {"layout": _LAYOUT, "prev": {**_S, "description": "이전 시도 layout.json 경로(비교용)"}, "json": _B}, ["layout"]),
    _tool("ports",
          "설비 포트 목록: 포트 칸, 면, 줄이 시작/끝나야 할 칸, 연결 여부. 좌표를 머리로 맞추지 말고 이것을 쓴다.",
          {"layout": _LAYOUT, "uid": {**_S, "description": "특정 설비만"}, "json": _B}, ["layout"]),
    _tool("route",
          "두 끝점 사이 벨트·파이프 경로(A*). 끝점은 'uid:포트번호', 'x,y', 'edge'(외부. 거점 배치의 벨트는 창고: 창고 입출력 라인에 붙일 "
          "창고 출력/입력 포트 자리를 함께 고름). add=true 와 item 을 주면 layout 에 줄과 브릿지(와 창고 포트)를 넣어 저장한다.",
          {"layout": _LAYOUT, "from": {**_S, "description": "시작: uid:k | x,y | edge"},
           "to": {**_S, "description": "끝: uid:k | x,y | edge"},
           "lane": {"type": "string", "enum": ["belt", "pipe"]},
           "item": _S, "id": {**_S, "description": "줄 id(생략하면 자동)"},
           "rate": {**_N, "description": "외부 공급 줄의 공급량(PPM)"},
           "add": _B, "out": {**_S, "description": "저장 경로(생략하면 layout 덮어쓰기)"}},
          ["layout", "from", "to"]),
    _tool("poles", "전력 기둥 자리 제안. add=true 면 layout 에 넣어 저장한다.",
          {"layout": _LAYOUT, "add": _B, "out": _S}, ["layout"]),
    _tool("split",
          "출력 포트 하나(from, 예: 자연채취1:0)의 흐름을 여러 입력 포트로 나눠 분류기 사슬과 컨트롤 포트를 놓고 배선해 저장한다. "
          "to 는 'uid:k=PPM'(그 설비 몫) 목록, 나머지를 받을 곳 하나는 '=PPM' 없이. 몫을 모두 적으면 마지막 갈래도 컨트롤 포트. "
          "벨트·파이프는 최대 유량으로 흘리려 하므로 적게 보내려면 컨트롤 포트가 필수다.",
          {"layout": _LAYOUT, "from": {**_S, "description": "출력 포트 uid:k"},
           "to": {**_LIST, "description": "'uid:k=PPM' 또는 나머지 'uid:k'"},
           "item": _S, "total": {**_N, "description": "보내는 줄 rate(자연채취·창고, 생략하면 기존 값)"},
           "out": _S}, ["layout", "from", "to"]),
    _tool("insert",
          "줄(line id)의 직선 칸에 컨트롤 포트(통과 속도 rate)를 끼우고 줄을 앞뒤 둘로 나눠 저장한다. 꺾이는 칸에는 못 놓는다.",
          {"layout": _LAYOUT, "line": _S, "rate": _N,
           "near": {"type": "string", "enum": ["end", "start"], "description": "받는 쪽 끝(기본) / 보내는 쪽 끝 가까이"},
           "out": _S}, ["layout", "line", "rate"]),
    _tool("draft",
          "(선택) 자동 초안. 배치 요청 JSON 또는 rates JSON(from_rates=true)으로 layout.json 을 만든다. 초안은 고칠 출발점이다. 큰 계획은 수십 초 걸린다.",
          {"request": {**_S, "description": "요청 JSON 또는 rates JSON 경로"},
           "out": _S, "from_rates": _B, "region": _S}, ["request"]),
    _tool("guide", "게임에서 따라 짓는 단계별 건설 안내서(HTML 한 파일)를 만들고 경로를 돌려준다.",
          {"layout": _LAYOUT, "out": _S}, ["layout"]),
    _tool("render", "배치 SVG 와 좌표표·검증 결과(Markdown)를 만든다.",
          {"layout": _LAYOUT, "out": {**_S, "description": "출력 파일 접두어"}}, ["layout"]),
]
TOOL_NAMES = {t["name"] for t in TOOLS}


def _path(p: str) -> str:
    q = Path(os.path.expanduser(p))
    if not q.is_absolute():
        q = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()) / q
    return str(q)


def _argv(name: str, a: dict) -> list[str]:
    """도구 인자 → efcli 인자."""
    out: list[str] = []

    def flag(key, opt):
        if a.get(key):
            out.append(opt)

    def opt(key, o, conv=str):
        if a.get(key) not in (None, ""):
            out.extend([o, conv(a[key])])

    if name == "rates":
        opt("region", "--region")
        for key, o in (("target", "-t"), ("maximize", "-m"), ("supply", "--supply"), ("forbid", "--forbid")):
            for v in a.get(key) or []:
                out.extend([o, v])
        flag("no_split_forge", "--no-split-forge")
        flag("no_power_balance", "--no-power-balance")
        flag("json", "--json")
        return out
    if name == "draft":
        out.append(_path(a["request"]))
        opt("out", "-o", _path)
        flag("from_rates", "--from-rates")
        opt("region", "--region")
        return out
    out.append(_path(a["layout"]))
    if name == "validate":
        opt("prev", "--prev", _path)
        flag("json", "--json")
    elif name == "ports":
        opt("uid", "--uid")
        flag("json", "--json")
    elif name == "route":
        out.extend(["--from", a["from"], "--to", a["to"]])
        opt("lane", "--lane")
        opt("item", "--item")
        opt("id", "--id")
        opt("rate", "--rate")
        flag("add", "--add")
        opt("out", "-o", _path)
    elif name == "poles":
        flag("add", "--add")
        opt("out", "-o", _path)
    elif name == "split":
        opt("from", "--from")
        for t in a.get("to") or []:
            out.extend(["--to", t])
        opt("item", "--item")
        opt("total", "--total")
        opt("out", "-o", _path)
    elif name == "insert":
        opt("line", "--line")
        opt("rate", "--rate")
        opt("near", "--near")
        opt("out", "-o", _path)
    elif name in ("guide", "render"):
        opt("out", "-o", _path)
    return out


def _run(cmd: str, argv: list[str]) -> tuple[int, str]:
    from .cli import main as cli_main
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        try:
            code = cli_main([cmd, *argv]) or 0
        except SystemExit as e:  # argparse 오류
            code = e.code if isinstance(e.code, int) else 2
        except Exception as e:  # noqa: BLE001 - 도구 오류로 돌려준다
            code = 3  # 1(검증 실패 등 정상 결과)과 구분
            buf.write(f"{type(e).__name__}: {e}\n")
    return code, buf.getvalue()


def call_tool(name: str, args: dict | None) -> dict:
    """tools/call 결과(content, isError)."""
    a = dict(args or {})
    if name not in TOOL_NAMES:
        return {"content": [{"type": "text", "text": f"알 수 없는 도구: {name}"}], "isError": True}
    spec = next(t for t in TOOLS if t["name"] == name)["inputSchema"]
    missing = [k for k in spec["required"] if a.get(k) in (None, "")]
    if missing:
        return {"content": [{"type": "text", "text": f"필수 인자 없음: {', '.join(missing)}"}], "isError": True}
    unknown = sorted(set(a) - set(spec["properties"]))
    if unknown:
        return {"content": [{"type": "text", "text": f"모르는 인자: {', '.join(unknown)}"}], "isError": True}
    save = a.pop("save_json", None) if name == "rates" else None
    if save:
        code, text = _run(name, _argv(name, {**a, "json": True}))
        if code in (0, 1) and text.lstrip().startswith("{"):
            Path(_path(save)).write_text(text, encoding="utf-8")
            if not a.get("json"):
                code, text = _run(name, _argv(name, a))
            text += f"\nJSON 저장 → {_path(save)}\n"
    else:
        code, text = _run(name, _argv(name, a))
    # validate/render/rates 는 '실패(1)'도 정상 결과다. 오류 표시는 실행 자체가 잘못된 경우만.
    soft = name in ("validate", "render", "rates") and code == 1
    is_error = code != 0 and not soft
    return {"content": [{"type": "text", "text": text or "(출력 없음)"}], "isError": is_error}


def handle(msg: dict) -> dict | None:
    """JSON-RPC 요청 하나 처리. 알림이면 None."""
    method, mid = msg.get("method"), msg.get("id")
    if mid is None:
        return None  # 알림(notifications/initialized 등)
    try:
        if method == "initialize":
            want = (msg.get("params") or {}).get("protocolVersion")
            ver = want if want in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0]
            res = {"protocolVersion": ver, "capabilities": {"tools": {}},
                   "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                   "instructions": "엔드필드 공장 도구. 숫자·좌표는 이 도구 출력만 인용하고, 배치는 validate 를 통과해야만 결과로 낸다."}
        elif method == "ping":
            res = {}
        elif method == "tools/list":
            res = {"tools": TOOLS}
        elif method == "tools/call":
            p = msg.get("params") or {}
            res = call_tool(p.get("name", ""), p.get("arguments"))
        else:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"method not found: {method}"}}
    except Exception as e:  # noqa: BLE001
        return {"jsonrpc": "2.0", "id": mid,
                "error": {"code": -32603, "message": f"{type(e).__name__}: {e}", "data": traceback.format_exc()}}
    return {"jsonrpc": "2.0", "id": mid, "result": res}


def serve(inp=None, out=None) -> None:
    inp = inp or sys.stdin
    out = out or sys.stdout
    for line in inp:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as e:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"parse error: {e}"}}
        else:
            if isinstance(msg, list):  # 일괄 요청
                replies = [r for r in (handle(m) for m in msg) if r]
                reply = replies or None
            else:
                reply = handle(msg)
        if reply is not None:
            out.write(json.dumps(reply, ensure_ascii=False) + "\n")
            out.flush()


def main() -> int:
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8")
        sys.stdout.reconfigure(encoding="utf-8")
    serve()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
