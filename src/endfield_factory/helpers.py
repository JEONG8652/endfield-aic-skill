"""배치안을 짜는 AI(또는 사람)가 필요할 때 부르는 도우미. 전체 배치는 정하지 않는다.

  efcli ports  layout.json [--uid U]           설비 포트 목록: 줄이 시작/끝나야 할 '바깥 칸', 방향, 연결 여부
  efcli route  layout.json --from A --to B [--lane belt|pipe] [--item 품목] [--add] [-o out.json]
               A, B: "<uid>:<포트번호>" | "x,y" | "edge"(가장자리 = 외부 공급/반출. 거점 배치의 벨트는
               창고: 창고 입출력 라인에 붙일 창고 출력/입력 포트 자리를 함께 골라 줌)
               기존 설비·줄을 피하는 최단 경로(꺾임 적게, 같은 종류와 직각이면 브릿지로 건넘)
  efcli poles  layout.json [--add] [-o out.json] 전력 범위 밖 설비를 덮는 전력 기둥 자리 제안

--add 는 결과를 layout 에 넣어 저장한다(-o 가 없으면 원래 파일에 덮어씀). 넣은 뒤에는 efcli validate 로 확인할 것.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .layout import Plan, Router
from .validate import BELT_UNDER, BRIDGES, CORES, PIPE_OVER, DIRS, FACES, OPP, POLE, WH_IN, WH_OUT, place, validate_layout

FACE_KO = {"N": "북", "E": "동", "S": "남", "W": "서"}


class HelperError(Exception):
    pass


def _validator(layout):
    return validate_layout(layout)["_validator"]


def ports(layout: dict, uid: str | None = None) -> list[dict]:
    """각 포트: 줄이 그 포트에 닿으려면 path 의 첫 칸(출력) 또는 마지막 칸(입력)이 out_cell 이어야 한다.
    출력 포트에서 나가는 줄은 out_cell 에서 face 방향으로 출발하고, 입력 포트로 들어가는 줄은 face 반대 방향으로 out_cell 에 들어와 끝난다."""
    v = _validator(layout)
    used = {}
    for ln in v.lines:
        for end in ("src", "dst"):
            e = ln.get(end)
            if isinstance(e, tuple):
                used[(e[0].uid, e[1])] = ln["id"]
    rows = []
    for p in v.placed.values():
        if uid and p.uid != uid:
            continue
        if p.m["id"] in BRIDGES or p.m["id"] == POLE:
            continue
        for k, port in enumerate(p.ports):
            rows.append({"uid": p.uid, "port": k, "dir": port["dir"], "lane": port["lane"], "group": port.get("group"),
                         "cell": list(port["cell"]), "face": port["face"], "out_cell": list(port["out_cell"]),
                         "line": used.get((p.uid, k))})
    return rows


def _dims(layout: dict, v, cells=()) -> tuple[int, int]:
    """설비를 놓을 수 있는 영역 크기: area, 없으면 거점 부지, 없으면 쓰인 칸 + 여유."""
    area = layout.get("area") or {}
    if area.get("w") and area.get("h"):
        return area["w"], area["h"]
    if v.base:
        return v.base["size"]["w"], v.base["size"]["h"]
    cells = list(cells)
    return (max((c[0] for c in cells), default=0) + 3, max((c[1] for c in cells), default=0) + 3)


def _edges(v, W, H) -> list:
    """외부 공급·반출 끝 칸과 안쪽 방향 [(칸, 안쪽 방향)].
    4번 협곡 거점: 창고 입출력 라인이 있는 테두리 쪽 첫 줄만. 그 밖: 영역 네 가장자리."""
    wl = (v.base or {}).get("warehouse_line") or {}
    if wl.get("placement") == "ring":
        out = []
        if "N" in wl.get("faces", []):
            out += [((x, 0), "S") for x in range(W) if (x, -1) in v.warehouse]
        if "W" in wl.get("faces", []):
            out += [((0, y), "E") for y in range(H) if (-1, y) in v.warehouse]
        return out
    return ([((x, 0), "S") for x in range(W)] + [((x, H - 1), "N") for x in range(W)]
            + [((0, y), "E") for y in range(H)] + [((W - 1, y), "W") for y in range(H)])


def _port_spots(v, mid: str, machines: dict, W: int, H: int, blocked: set) -> dict:
    """창고 포트(3×1)를 창고 입출력 라인에 붙일 수 있는 자리. {(바깥 칸, 포트 방향): (spec, 차지 칸)}.
    포트 반대쪽 변 3칸이 모두 라인에 맞닿고, 차지 칸이 부지 안의 빈 칸인 자리."""
    bus = getattr(v, "bus_cells", set())
    out = {}
    if not bus:
        return out
    near = {(c[0] + dx, c[1] + dy) for c in bus for dx, dy in DIRS.values()} - bus
    m = machines[mid]
    for rot in (0, 90, 180, 270):
        w, h = (m["h"], m["w"]) if rot % 180 else (m["w"], m["h"])
        seen = set()
        for cx, cy in near:
            for ox in range(w):
                for oy in range(h):
                    x, y = cx - ox, cy - oy
                    if (x, y) in seen:
                        continue
                    seen.add((x, y))
                    if x < 0 or y < 0 or x + w > W or y + h > H:
                        continue
                    p = place("p", m, {"x": x, "y": y, "rot": rot})
                    if p.cells & blocked:
                        continue
                    port = p.ports[0]
                    dx, dy = DIRS[OPP[port["face"]]]
                    edge = [c for c in p.cells if (c[0] + dx, c[1] + dy) not in p.cells]
                    if all((c[0] + dx, c[1] + dy) in bus for c in edge):
                        out[(tuple(port["out_cell"]), port["face"])] = ({"id": mid, "x": x, "y": y, "rot": rot}, p.cells)
    return out


def _router(layout: dict, v, keep_free=()):
    area = layout.get("area") or {}
    cells = set()
    for p in v.placed.values():
        cells |= p.cells
    for ln in v.lines:
        cells |= set(ln["path"])
    W, H = _dims(layout, v, cells)
    blocked, pipe_over, belt_under = set(), set(), set()
    for p in v.placed.values():
        if p.m["id"] not in BRIDGES:
            blocked |= p.cells
            if p.m["id"] in PIPE_OVER:
                pipe_over |= p.cells
            if p.m["id"] in BELT_UNDER:
                belt_under |= p.cells
    blocked |= set(v.blocked)
    ring = v.ring if v.base else 0
    if v.base:   # 거점: 벨트·파이프는 경계 밖 테두리까지 갈 수 있다
        bw, bh = v.base["size"]["w"], v.base["size"]["h"]
        r = Router(bw + 2 * ring, bh + 2 * ring, blocked, pipe_over, -ring, -ring, belt_under, (0, 0, bw, bh))
    else:
        r = Router(W, H, blocked, pipe_over, belt_under=belt_under)
    for ln in v.lines:
        pl = Plan(ln["id"], ln.get("item") or "", ln["lane"], "x", "x", 0.0, path=list(ln["path"]))
        r.commit(pl, pl.path, [])
    # 다른 설비의 빈 포트 바깥 칸은 비워 둔다(나중에 그 포트를 쓸 수 있게)
    for p in v.placed.values():
        for port in p.ports:
            c = port["out_cell"]
            if c not in keep_free and c not in r.cells:
                r.reserved[c] = "__port__"
                r.reserved_lane[c] = port["lane"]
    return r, W, H


def _endpoint(spec: str, v, want: str):
    """want: 'output'(출발) | 'input'(도착). 반환 (cell, face 또는 None, port 정보)."""
    if spec == "edge":
        return "edge", None, None
    if ":" in spec:
        uid, k = spec.rsplit(":", 1)
        p = v.placed.get(uid)
        if not p:
            raise HelperError(f"설비 uid '{uid}' 없음")
        port = p.ports[int(k)]
        if port["dir"] != want:
            raise HelperError(f"{uid}:{k}는 {'출력' if port['dir'] == 'output' else '입력'} 포트입니다")
        return tuple(port["out_cell"]), port["face"], port
    x, y = (int(t) for t in spec.split(","))
    return (x, y), None, None


def route(layout: dict, src: str, dst: str, lane: str | None = None, max_expand: int = 200000) -> dict:
    v = _validator(layout)
    a, a_face, a_port = _endpoint(src, v, "output")
    b, b_face, b_port = _endpoint(dst, v, "input")
    if a == "edge" and b == "edge":
        raise HelperError("출발과 도착이 모두 edge 일 수 없습니다")
    lane = lane or (a_port or b_port or {}).get("lane")
    if lane not in ("belt", "pipe"):
        raise HelperError("--lane belt|pipe 를 지정하세요")
    keep = {c for c in (a, b) if c != "edge"}
    r, W, H = _router(layout, v, keep)
    plan = Plan("__new__", "", lane, "x", "x", 0.0)
    spots = None
    if v.base and lane == "belt" and "edge" in (a, b):
        # 거점 배치의 벨트: 외부 대신 창고 포트. 출발이면 창고 출력 포트, 도착이면 창고 입력 포트 자리를 고른다
        mid = WH_OUT if a == "edge" else WH_IN
        spots = _port_spots(v, mid, v.machines, W, H, set(r.blocked) | set(r.cells))
        if not spots:
            raise HelperError("창고 포트를 붙일 자리가 없습니다. 무릉은 창고 입출력 핵심 장치(log_hongs_bus_source)와 "
                              "기초 장치(log_hongs_bus)를 먼저 놓으세요. 4번 협곡은 테두리 라인 옆 첫 줄(y = 0)이 비어 있어야 합니다")
        for _, cells in spots.values():
            r.blocked |= cells        # 포트 자리 위로는 벨트를 깔지 않는다
        for (c, f) in spots:
            r.blocked.discard(c)
        edges = [(c, f) for (c, f) in spots] if a == "edge" else [(c, OPP[f]) for (c, f) in spots]
    else:
        edges = _edges(v, W, H)
    if not edges:
        raise HelperError("외부 공급·반출을 이을 가장자리 칸이 없습니다")
    if a == "edge":
        starts = list(edges)
    elif a_face:
        starts = [(a, a_face)]
    else:
        starts = [(a, f) for f in FACES]
    if b == "edge" and spots is not None:
        ends = {c for c, _ in edges}

        def goal(c, h):
            return c in ends

        def hfun(c):
            return min(abs(c[0] - e[0]) + abs(c[1] - e[1]) for e in ends)
    elif b == "edge":
        exits = {(c, OPP[d]) for c, d in edges}   # 바깥을 보고 끝남

        def goal(c, h):
            return (c, h) in exits

        faces = {d for _, d in edges}   # 안쪽 방향: S=북쪽 경계, N=남쪽, E=서쪽, W=동쪽

        def hfun(c):
            dist = []
            if "S" in faces:
                dist.append(abs(c[1]))
            if "N" in faces:
                dist.append(abs(H - 1 - c[1]))
            if "E" in faces:
                dist.append(abs(c[0]))
            if "W" in faces:
                dist.append(abs(W - 1 - c[0]))
            return min(dist)
    else:
        def goal(c, h):
            return c == b and (b_face is None or h != b_face)

        def hfun(c):
            return abs(c[0] - b[0]) + abs(c[1] - b[1])
    if a == "edge":
        starts = sorted(starts, key=lambda s: hfun(s[0]))[:40]
    res = r.route(plan, starts, goal, hfun, max_expand=max_expand)
    if res is None:
        raise HelperError("경로 없음: 막힌 칸·다른 줄·빈 포트 앞 칸을 피해서는 이을 수 없습니다. 설비를 옮기거나 간격을 넓히세요")
    path, bridges = res
    port = None
    if spots is not None:
        if a == "edge":
            port = next((s for (c, f), (s, cells) in spots.items() if c == tuple(path[0])), None)
        else:
            port = next((s for (c, f), (s, cells) in spots.items() if c == tuple(path[-1])
                         and not (cells & {tuple(q) for q in path})), None)
        if port is None:
            raise HelperError("창고 포트 자리와 경로를 맞추지 못했습니다")
    turns = sum(1 for i in range(1, len(path) - 1)
                if (path[i][0] - path[i - 1][0], path[i][1] - path[i - 1][1]) != (path[i + 1][0] - path[i][0], path[i + 1][1] - path[i][1]))
    return {"lane": lane, "path": [list(c) for c in path], "bridges": [list(c) for c in bridges],
            "from_external": a == "edge" and port is None, "to_external": b == "edge" and port is None,
            "warehouse_port": port, "length": len(path), "turns": turns, "runs": runs(path)}


def runs(path) -> list[str]:
    """경로를 깔 칸 묶음으로 줄인다: '(3,0)부터 남쪽으로 3칸 → (3,2)'. 칸의 방향 = 다음 칸으로 가는 방향(마지막 칸은 앞 칸과 같음)."""
    path = [tuple(c) for c in path]
    if not path:
        return []
    if len(path) == 1:
        return [f"{path[0]} 한 칸"]
    heads = []
    for i, c in enumerate(path):
        a, b = (c, path[i + 1]) if i + 1 < len(path) else (path[i - 1], c)
        heads.append(next(k for k, (dx, dy) in DIRS.items() if (a[0] + dx, a[1] + dy) == b))
    out, i = [], 0
    while i < len(path):
        j = i
        while j + 1 < len(path) and heads[j + 1] == heads[i]:
            j += 1
        out.append(f"{path[i]}부터 {FACE_KO[heads[i]]}쪽으로 {j - i + 1}칸 → {path[j]}")
        i = j + 1
    return out


def add_route(layout: dict, res: dict, item: str, line_id: str | None = None, rate: float | None = None) -> dict:
    kind = "belts" if res["lane"] == "belt" else "pipes"
    ln = {"id": line_id or f"{item}{len(layout.get(kind, [])) + 1}", "item": item, "path": res["path"]}
    if res["from_external"]:
        ln["from"] = "external"
        if rate is not None:
            ln["rate"] = rate
    if res["to_external"]:
        ln["to"] = "external"
    port = res.get("warehouse_port")
    if port:   # 창고 포트도 함께 놓는다. 창고 출력 포트는 꺼내는 양을 정할 수 없다(늘 30)
        if port["id"] == WH_OUT and rate is not None and float(rate) < 30 - 1e-9:
            raise HelperError("창고 출력 포트는 꺼내는 양을 정할 수 없습니다(늘 30). --rate 없이 깐 뒤 "
                              "insert --line 줄id --rate 양 으로 아이템 컨트롤 포트를 끼우세요")
        n = sum(1 for m in layout.get("machines", []) if m["id"] == port["id"])
        tag = "창고출력" if port["id"] == WH_OUT else "창고입력"
        layout.setdefault("machines", []).append({"uid": f"{tag}{n + 1}", **port})
    layout.setdefault(kind, []).append(ln)
    n = sum(1 for m in layout.get("machines", []) if m["id"] in BRIDGES)
    have = {(m["x"], m["y"]) for m in layout.get("machines", []) if m["id"] in BRIDGES}
    for c in res["bridges"]:
        if tuple(c) in have:
            continue
        n += 1
        layout["machines"].append({"uid": f"브릿지{n}", "id": "log_connector" if res["lane"] == "belt" else "pipe_connector",
                                   "x": c[0], "y": c[1], "rot": 0})
    return layout


def poles(layout: dict) -> list[dict]:
    """전력 범위 밖인 전력 소비 설비를 덮는 기둥 자리(탐욕). 기존 기둥은 그대로 둔다."""
    res = validate_layout(layout)
    v = res["_validator"]
    need_uids = {e["where"] for e in res["errors"] if e["code"] == "전력 미연결"}
    need = [v.placed[u] for u in need_uids if u in v.placed]
    if not need:
        return []
    occupied = set()
    for p in v.placed.values():
        occupied |= p.cells
    for ln in v.lines:
        occupied |= set(ln["path"])
    for p in v.placed.values():
        for port in p.ports:
            occupied.add(port["out_cell"])
    occupied |= set(v.blocked)
    W, H = _dims(layout, v, occupied)
    pole_m = v.machines[POLE]
    cands = []
    for x in range(W - 1):
        for y in range(H - 1):
            cells = {(x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)}
            if cells & occupied:
                continue
            pp = place("pole", pole_m, {"x": x, "y": y, "rot": 0})
            cov = set()
            for r in pp.ranges:
                rx, ry, rw, rh = r["rect"]
                cov |= {(a, b) for a in range(rx, rx + rw) for b in range(ry, ry + rh)}
            cands.append(((x, y), cells, cov))
    left, out, taken = list(need), [], set()
    while left:
        best = None
        for (x, y), cells, cov in cands:
            if cells & taken:
                continue
            hit = [p for p in left if p.cells & cov]
            if hit and (best is None or len(hit) > len(best[2])):
                best = ((x, y), cells, hit)
        if best is None:
            raise HelperError("전력 기둥을 놓을 빈 2×2 자리가 없습니다: " + ", ".join(p.uid for p in left))
        out.append({"x": best[0][0], "y": best[0][1], "covers": [p.uid for p in best[2]]})
        taken |= best[1]
        left = [p for p in left if p not in best[2]]
    return out


def _area(layout, v):
    """분배·끼우기에 쓸 영역: layout 의 area, 없으면 거점 부지 크기."""
    if layout.get("area"):
        return
    if v.base:
        layout["area"] = {"w": v.base["size"]["w"], "h": v.base["size"]["h"]}
    else:
        raise HelperError("layout 에 area(w, h)가 필요합니다")


def split(layout: dict, src: str, targets: list[str], item: str | None = None, total: float | None = None) -> dict:
    """src 출력 포트('uid:k')의 흐름을 targets('uid:k=PPM', 나머지를 받을 곳 하나는 'uid:k')로 나눈다.
    분류기 사슬과 컨트롤 포트를 놓고 배선한다(예: 자연채취 120 → 6 · 54 · 나머지 60).
    src 에서 나가던 줄과 targets 로 들어오던 줄은 지우고 다시 깐다. 몫을 모두 적으면(나머지 없음) 마지막 갈래도 컨트롤 포트."""
    from . import layout as L
    v = _validator(layout)
    try:
        su, sk = src.rsplit(":", 1)
        sp = v.placed[su]
        sport = sp.ports[int(sk)]
    except (ValueError, KeyError, IndexError):
        raise HelperError(f"출발 포트를 찾을 수 없습니다: {src}")
    if sport["dir"] != "output":
        raise HelperError(f"{src}는 출력 포트가 아닙니다")
    lane = sport["lane"]
    ends, rest = [], None
    for t in targets:
        end, _, r = t.partition("=")
        try:
            tu, tk = end.rsplit(":", 1)
            q = v.placed[tu]
            port = q.ports[int(tk)]
        except (ValueError, KeyError, IndexError):
            raise HelperError(f"받는 포트를 찾을 수 없습니다: {end}")
        if port["dir"] != "input" or port["lane"] != lane:
            raise HelperError(f"{end}는 {'벨트' if lane == 'belt' else '파이프'} 입력 포트가 아닙니다")
        e = {"end": end, "cell": tuple(port["out_cell"]), "rate": float(r) if r else None, "id": None}
        if e["rate"] is None:
            if rest is not None:
                raise HelperError("나머지를 받을 곳('=PPM' 없음)은 하나만 적을 수 있습니다")
            rest = e
        else:
            ends.append(e)
    old = [ln for ln in v.lines if (isinstance(ln.get("src"), tuple) and (ln["src"][0].uid, ln["src"][1]) == (su, int(sk)))
           or (isinstance(ln.get("dst"), tuple) and f"{ln['dst'][0].uid}:{ln['dst'][1]}" in {e["end"] for e in ends + [rest] if e})]
    if item is None:
        items = {ln["item"] for ln in old if ln.get("item")}
        if len(items) != 1:
            raise HelperError("품목을 정할 수 없습니다. --item 을 주세요")
        item = items.pop()
    port_src = su in v.placed and v.placed[su].m["id"] in CORES | {WH_OUT}
    if port_src:        # 창고·코어 출력 포트는 꺼내는 양을 정할 수 없다(늘 줄 최대)
        if total is not None:
            raise HelperError("창고·코어 출력 포트는 꺼내는 양을 정할 수 없습니다. --total 없이 쓰고, 양은 갈래의 컨트롤 포트로 정하세요")
    elif total is None:
        rates = [ln["spec"].get("rate") for ln in old if isinstance(ln.get("src"), tuple) and ln["src"][0].uid == su
                 and ln["spec"].get("rate") is not None]
        total = float(rates[0]) if rates else None
    kind = "belts" if lane == "belt" else "pipes"
    gone = {ln["id"] for ln in old}
    for k in ("belts", "pipes"):
        layout[k] = [ln for ln in layout.get(k, []) if ln.get("id") not in gone]
    _area(layout, v)
    n = 1 + sum(1 for m in layout.get("machines", []) if str(m.get("uid", "")).startswith("분배"))
    all_ends = ends + ([rest] if rest else [])
    for i, e in enumerate(all_ends):
        e["id"] = f"{item}분배{n}-{i + 1}"
    machines = v.machines
    try:
        L.build_split(layout, machines, src, item, all_ends, 0, (f"분배{n}", f"조절{n}"), sys.modules[__name__],
                      total=total, limit_last=rest is None, lane=lane)
    except L.LayoutError as e:
        raise HelperError(str(e))
    return {"item": item, "lane": lane, "removed": sorted(gone), "kind": kind,
            "added": [m["uid"] for m in layout["machines"] if str(m["uid"]).startswith((f"분배{n}-", f"조절{n}-"))]}


def insert(layout: dict, line_id: str, rate: float, near: str = "end") -> dict:
    """줄 line_id 의 직선 칸에 컨트롤 포트(통과 속도 rate)를 끼운다. 받는 쪽 끝(near=end) 또는 보내는 쪽 끝(start)에 가까운 칸부터."""
    from . import layout as L
    v = _validator(layout)
    for kind in ("belts", "pipes"):
        ln = next((x for x in layout.get(kind, []) if x.get("id") == line_id), None)
        if ln is not None:
            break
    else:
        raise HelperError(f"줄 {line_id}가 없습니다")
    _area(layout, v)
    mid = "log_admission" if kind == "belts" else "pipe_admission"
    n = 1 + sum(1 for m in layout.get("machines", []) if m["id"] in ("log_admission", "pipe_admission"))
    uid = f"조절{n}"
    while any(m.get("uid") == uid for m in layout["machines"]):
        n += 1
        uid = f"조절{n}"
    try:
        L.insert_admission(layout, v.machines, ln, rate, mid, uid, near)
    except L.LayoutError as e:
        raise HelperError(str(e))
    return {"uid": uid, "id": mid, "line": line_id, "tail": f"{line_id}~"}


def _save(layout, path_in: Path, out: Path | None):
    dst = out or path_in
    dst.write_text(json.dumps(layout, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return dst


def main_ports(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="efcli ports", description="설비 포트 목록")
    ap.add_argument("layout", type=Path)
    ap.add_argument("--uid")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    rows = ports(json.loads(a.layout.read_text(encoding="utf-8")), a.uid)
    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
        return 0
    print("| uid:포트 | 방향 | 종류 | 묶음 | 포트 칸 | 면 | 줄이 닿을 칸 | 연결 |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for r in rows:
        d = "출력" if r["dir"] == "output" else "입력"
        print(f"| {r['uid']}:{r['port']} | {d} | {'벨트' if r['lane'] == 'belt' else '파이프'} | {r['group'] or ''} | "
              f"{tuple(r['cell'])} | {FACE_KO[r['face']]} | {tuple(r['out_cell'])} | {r['line'] or '비어 있음'} |")
    return 0


def main_route(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="efcli route", description="두 끝점 사이 벨트·파이프 경로")
    ap.add_argument("layout", type=Path)
    ap.add_argument("--from", dest="src", required=True)
    ap.add_argument("--to", dest="dst", required=True)
    ap.add_argument("--lane", choices=["belt", "pipe"])
    ap.add_argument("--item")
    ap.add_argument("--id")
    ap.add_argument("--rate", type=float, help="외부 공급 줄의 공급량(PPM)")
    ap.add_argument("--add", action="store_true")
    ap.add_argument("-o", "--out", type=Path)
    a = ap.parse_args(argv)
    layout = json.loads(a.layout.read_text(encoding="utf-8"))
    try:
        res = route(layout, a.src, a.dst, a.lane)
    except HelperError as e:
        print(f"실패: {e}", file=sys.stderr)
        return 1
    if a.add:
        if not a.item:
            print("--add 에는 --item 이 필요합니다", file=sys.stderr)
            return 2
        dst = _save(add_route(layout, res, a.item, a.id, a.rate), a.layout, a.out)
        print(f"추가 → {dst}: {res['lane']} {res['length']}칸, 꺾임 {res['turns']}, 브릿지 {len(res['bridges'])}")
        for t in res["runs"]:
            print(f"  {t}")
        return 0
    print(json.dumps(res, ensure_ascii=False))
    return 0


def main_poles(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="efcli poles", description="전력 기둥 자리 제안")
    ap.add_argument("layout", type=Path)
    ap.add_argument("--add", action="store_true")
    ap.add_argument("-o", "--out", type=Path)
    a = ap.parse_args(argv)
    layout = json.loads(a.layout.read_text(encoding="utf-8"))
    try:
        got = poles(layout)
    except HelperError as e:
        print(f"실패: {e}", file=sys.stderr)
        return 1
    if not got:
        print("모든 전력 설비가 이미 전력 범위 안입니다")
        return 0
    for p in got:
        print(f"기둥 ({p['x']}, {p['y']}): {', '.join(p['covers'])}")
    if a.add:
        layout.setdefault("poles", []).extend({"x": p["x"], "y": p["y"]} for p in got)
        print(f"추가 → {_save(layout, a.layout, a.out)}")
    return 0


def main_split(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="efcli split", description="출력 포트 하나의 흐름을 분류기·컨트롤 포트로 나눠 배선")
    ap.add_argument("layout", type=Path)
    ap.add_argument("--from", dest="src", required=True, help="출력 포트 uid:k (예: 자연채취1:0)")
    ap.add_argument("--to", dest="dst", action="append", required=True,
                    help="받는 포트 'uid:k=PPM'(몫) 또는 'uid:k'(나머지, 하나만). 여러 번")
    ap.add_argument("--item")
    ap.add_argument("--total", type=float, help="보내는 쪽 줄의 rate(자연채취 출구. 생략하면 기존 줄 값. 창고·코어 출력 포트는 쓰지 않음)")
    ap.add_argument("-o", "--out", type=Path)
    a = ap.parse_args(argv)
    layout = json.loads(a.layout.read_text(encoding="utf-8"))
    try:
        r = split(layout, a.src, a.dst, a.item, a.total)
    except HelperError as e:
        print(f"실패: {e}", file=sys.stderr)
        return 1
    print(f"분배 → {_save(layout, a.layout, a.out)}: {r['item']} 지운 줄 {', '.join(r['removed']) or '없음'}, "
          f"놓은 설비 {', '.join(r['added']) or '없음'}")
    return 0


def main_insert(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="efcli insert", description="줄의 직선 칸에 컨트롤 포트(통과 속도) 끼우기")
    ap.add_argument("layout", type=Path)
    ap.add_argument("--line", required=True, help="줄 id")
    ap.add_argument("--rate", type=float, required=True, help="통과 속도 PPM")
    ap.add_argument("--near", choices=["end", "start"], default="end", help="받는 쪽(end, 기본) / 보내는 쪽 끝 가까이")
    ap.add_argument("-o", "--out", type=Path)
    a = ap.parse_args(argv)
    layout = json.loads(a.layout.read_text(encoding="utf-8"))
    try:
        r = insert(layout, a.line, a.rate, a.near)
    except HelperError as e:
        print(f"실패: {e}", file=sys.stderr)
        return 1
    print(f"끼움 → {_save(layout, a.layout, a.out)}: {r['uid']}({r['id']}, {a.rate:g} PPM), 줄 {r['line']} → {r['uid']} → {r['tail']}")
    return 0
