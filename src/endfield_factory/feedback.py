"""배치 피드백: cost 하나 대신 "어디를 고치면 되는지"를 읽을 수 있게 결과를 풀어 준다(재희 님 2026-12-19 1단계).

1. 층 비교(tiers): 위층부터 비교하고, 위층이 같을 때만 아래층을 본다.
     오류 수 → 목표 미달 PPM → 규칙 감점(경계 걸침·테두리 설비·테두리 암관·명회로 낭비, 점수 가중 합)
     → 면적(감싸는 사각형) → 줄 칸(벨트 + 파이프) → 다리·기둥(6×다리 + 4×기둥)
   cost 는 예전 결과와 비교하도록 참고값으로 계속 낸다.
2. 이론 하한 대비 비율(metrics)
     설비 면적 = 설비가 차지한 칸 수(코어·창고 라인·다리 제외) → 면적 배율 = 면적 ÷ 설비 면적
     쓰인 칸 = 설비·줄이 차지한 칸 → 활용률 = 쓰인 칸 ÷ 면적
     줄 하한 = 설비끼리 잇는 줄마다 출발 포트 바깥 칸과 도착 포트 바깥 칸 사이 맨해튼 거리 + 1
              (외부·창고 끝이 있는 줄은 하한을 모르므로 실제 길이를 그대로 넣는다)
3. 고칠 곳(hotspots): 많이 돌아가는 줄, 빈 행·열, 멀리 떨어진 짝 설비, 규칙 감점을 받은 설비·영역.
   감싸는 사각형이 80×60 이하면 글자 지도에 표시한다.
4. 이전 시도와 비교(compare): 층마다 변화, 움직인 설비, 길이가 바뀐 줄.
"""
from __future__ import annotations

from . import validate as V
from .render import display_name

TIER_NAMES = ["오류", "목표 미달 PPM", "규칙 감점", "면적", "줄 칸", "다리·기둥"]
RULE_PARTS = ("straddle", "ring", "ring_conduit", "zone_waste", "natural_excess")
MAP_MAX = (80, 60)
FAR_GAP = 4          # 짝 설비 사이 빈 칸이 이보다 많으면 "멀리 떨어짐"(줄이 지나갈 간격 2~4칸 기준)
TOP_DETOURS = 5
SYMBOLS = "ABCDEFGIJKLMNOPQRSTUVWYZabcdefghijkmnopqrstuvwyz0123456789"   # H(파이프)·X(막힌 칸)·x·l 은 뺌
EMPTY_RECT_MIN = 20  # 이 칸 수 이상인 가장 큰 빈 사각형을 짚는다


def tiers(score: dict) -> list:
    p, w = score["parts"], score["weights"]
    rule = sum(w[k] * p.get(k, 0) for k in RULE_PARTS)
    return [score["errors"], round(p["target_shortfall_ppm"], 4), round(rule, 4), p["area"],
            p["belt_cells"] + p["pipe_cells"], w["bridges"] * p["bridges"] + w["poles"] * p["poles"]]


def compare_tiers(a: list, b: list) -> int:
    """a 가 b 보다 나으면 -1, 같으면 0, 나쁘면 1(위층부터)."""
    for x, y in zip(a, b):
        if abs(x - y) > 1e-9:
            return -1 if x < y else 1
    return 0


def _port_out(end):
    p, k = end
    return tuple(p.ports[k]["out_cell"])


def line_lb(ln) -> int | None:
    """설비끼리 잇는 줄의 길이 하한(포트 바깥 칸 사이 맨해튼 거리 + 1). 외부·창고 끝이면 None."""
    s, d = ln.get("src"), ln.get("dst")
    if not (isinstance(s, tuple) and isinstance(d, tuple)):
        return None
    a, b = _port_out(s), _port_out(d)
    return abs(a[0] - b[0]) + abs(a[1] - b[1]) + 1


def corners(path) -> list:
    """경로의 시작·꺾는 점·끝."""
    path = [tuple(c) for c in path]
    if len(path) <= 2:
        return path
    out = [path[0]]
    for i in range(1, len(path) - 1):
        d1 = (path[i][0] - path[i - 1][0], path[i][1] - path[i - 1][1])
        d2 = (path[i + 1][0] - path[i][0], path[i + 1][1] - path[i][1])
        if d1 != d2:
            out.append(path[i])
    out.append(path[-1])
    return out


def _gap(a, b) -> int:
    """두 설비 사각형 사이 빈 칸 수(가로 + 세로)."""
    gx = max(0, max(a.x, b.x) - min(a.x + a.w, b.x + b.w))
    gy = max(0, max(a.y, b.y) - min(a.y + a.h, b.y + b.h))
    return gx + gy


def _runs(nums) -> list:
    out = []
    for n in sorted(nums):
        if out and n == out[-1][1] + 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return out


def build(v) -> dict:
    sc = v.report.get("score")
    if not sc:
        return {}
    excluded = V.CORES | {V.BUS_SEG, V.BUS_SRC}
    machines = [p for p in v.placed.values() if p.m["id"] not in excluded]
    mcells = set()
    for p in machines:
        if p.m["id"] not in V.BRIDGES:
            mcells |= p.cells
    lcells = set()
    for ln in v.lines:
        lcells |= set(ln.get("path") or [])
    bb = sc["bbox"]
    area = bb["w"] * bb["h"]
    used = (mcells | lcells | {c for p in machines for c in p.cells}) & _bbox_cells(bb)
    line_len = sum(len(ln.get("path") or []) for ln in v.lines)
    lbs = []
    for ln in v.lines:
        if not ln.get("path"):
            continue
        lb = line_lb(ln)
        lbs.append((ln, lb if lb is not None else len(ln["path"])))
    line_lb_sum = sum(lb for _, lb in lbs)
    n_machines = sum(1 for p in machines if p.m["id"] not in V.BRIDGES and p.m["id"] != V.POLE)
    metrics = {
        "area": area, "machine_cells": len(mcells), "used_cells": len(used),
        "area_ratio": round(area / len(mcells), 2) if mcells else None,
        "utilization": round(len(used) / area, 3) if area else None,
        "line_cells": line_len, "line_lb": line_lb_sum,
        "line_ratio": round(line_len / line_lb_sum, 2) if line_lb_sum else None,
        "machines": n_machines,
        "bridges": sc["parts"]["bridges"], "poles": sc["parts"]["poles"],
    }
    hot = []
    # 1) 많이 돌아가는 줄
    det = sorted(((len(ln["path"]) - lb, ln, lb) for ln, lb in lbs if len(ln["path"]) - lb > 0),
                 key=lambda t: (-t[0], t[1]["id"]))
    detours = []
    for ex, ln, lb in det[:TOP_DETOURS]:
        a, b = _port_out(ln["src"]), _port_out(ln["dst"])
        kind = "벨트" if ln["lane"] == "belt" else "파이프"
        cs = corners(ln["path"])
        msg = (f"{kind} '{ln['id']}' {len(ln['path'])}칸(하한 {lb}, +{ex}): " + "→".join(f"({c[0]},{c[1]})" for c in cs)
               + f". {v._name(ln['src'][0])} 출력과 {v._name(ln['dst'][0])} 입력이 가로 {abs(a[0] - b[0])}·세로 {abs(a[1] - b[1])}칸"
               + (f", 꺾임 {len(cs) - 2}번" if len(cs) > 2 else ""))
        detours.append({"id": ln["id"], "len": len(ln["path"]), "lb": lb, "excess": ex, "corners": [list(c) for c in cs],
                        "msg": msg})
        hot.append({"kind": "돌아가는 줄", "msg": msg, "cells": [list(c) for c in ln["path"]]})
    # 2) 빈 행·열(감싸는 사각형 안)
    empty_rows, empty_cols = [], []
    if area:
        ys = {c[1] for c in used}
        xs = {c[0] for c in used}
        for a, b in _runs(y for y in range(bb["y"], bb["y"] + bb["h"]) if y not in ys):
            n = b - a + 1
            msg = (f"행 y={a}" + (f"~{b}" if b > a else "") + f"({n}줄) 비어 있음 → 그 아래(y>{b})를 {n}칸 올리면 "
                   f"면적 -{n * bb['w']}")
            empty_rows.append({"from": a, "to": b, "save": n * bb["w"], "msg": msg})
            hot.append({"kind": "빈 행", "msg": msg})
        for a, b in _runs(x for x in range(bb["x"], bb["x"] + bb["w"]) if x not in xs):
            n = b - a + 1
            msg = (f"열 x={a}" + (f"~{b}" if b > a else "") + f"({n}줄) 비어 있음 → 그 오른쪽(x>{b})을 {n}칸 당기면 "
                   f"면적 -{n * bb['h']}")
            empty_cols.append({"from": a, "to": b, "save": n * bb["h"], "msg": msg})
            hot.append({"kind": "빈 열", "msg": msg})
    # 2-2) 가장 큰 빈 사각형(감싸는 사각형 안)
    empty_rect = None
    if area:
        r = largest_empty_rect(bb, used)
        if r and r[2] * r[3] >= EMPTY_RECT_MIN:
            x, y, w, h = r
            msg = (f"빈 사각형 ({x},{y})~({x + w - 1},{y + h - 1}) {w}×{h}={w * h}칸 → 바깥쪽 설비를 이 자리로 옮기거나, "
                   f"이 빈 곳이 감싸는 사각형 가장자리에 오게 배치를 다시 짜면 면적이 줄어듦")
            empty_rect = {"rect": [x, y, w, h], "cells": w * h, "msg": msg}
            hot.append({"kind": "빈 사각형", "msg": msg})
    # 3) 멀리 떨어진 짝 설비(줄로 이어진 두 설비)
    far, seen = [], set()
    for ln in v.lines:
        s, d = ln.get("src"), ln.get("dst")
        if not (isinstance(s, tuple) and isinstance(d, tuple)) or s[0] is d[0]:
            continue
        a, b = s[0], d[0]
        if a.m["id"] in V.LOGISTIC_NODES | V.BRIDGES or b.m["id"] in V.LOGISTIC_NODES | V.BRIDGES:
            continue
        key = tuple(sorted((a.uid, b.uid)))
        g = _gap(a, b)
        if g > FAR_GAP and key not in seen:
            seen.add(key)
            msg = f"{v._name(a)} → {v._name(b)} 사이 빈 칸 {g}(권장 2~{FAR_GAP}) → 가까이 붙이면 줄 '{ln['id']}'이 짧아짐"
            far.append({"a": a.uid, "b": b.uid, "gap": g, "line": ln["id"], "msg": msg})
    for f in sorted(far, key=lambda f: -f["gap"]):
        hot.append({"kind": "멀리 떨어진 짝", "msg": f["msg"]})
    # 4) 규칙 감점
    rule = []
    for uid in getattr(v, "straddle", []):
        rule.append(f"부지 경계 걸침 {uid}(감점 {V.Validator.SCORE_WEIGHTS['straddle']:g})")
    for p in v.placed.values():
        if v._in_ring(p):
            w = "ring_conduit" if p.m["id"] in V.CONDUIT_IN | V.CONDUIT_OUT else "ring"
            rule.append(f"테두리 설비 {p.uid}(감점 {V.Validator.SCORE_WEIGHTS[w]:g})")
    for row in v.report.get("natural_outlets", []):
        extra = row["outlets"] - row["need"]
        if extra > 0:
            rule.append(f"자연채취 출구 {row['item']} {row['outlets']}개(필요 {row['need']}개, 감점 "
                        f"{extra * V.Validator.SCORE_WEIGHTS['natural_excess']:g}) → 출구 하나에서 파이프 분류기·컨트롤 포트로 나눠 쓰기")
    for z in getattr(v, "zones", []):
        cells = V.rect_cells(z["rect"])
        conv = V.ENV_CONVERT.get(z.get("kind")) or {}
        on = set()
        for ln in v.lines:
            if ln["lane"] == "belt" and ln.get("item") in conv:
                on |= set(ln["path"]) & cells
        waste = len(cells) - len(on)
        if waste:
            rule.append(f"명회로 영역 {tuple(z['rect'])} 낭비 {waste}칸(감점 {waste * V.Validator.SCORE_WEIGHTS['zone_waste']:g})"
                        " → 변환할 벨트를 영역 안에서 더 지나게")
    for r in rule:
        hot.append({"kind": "규칙 감점", "msg": r})
    # 층 순서(규칙 감점 → 면적 → 줄)대로, 같은 종류 안에서는 이득이 큰 것부터
    order = {"규칙 감점": 0, "빈 사각형": 1, "빈 행": 2, "빈 열": 2, "멀리 떨어진 짝": 3, "돌아가는 줄": 4}
    far.sort(key=lambda f: -f["gap"])
    keep_far = {f["msg"] for f in far[:TOP_DETOURS]}
    hot = [h for h in hot if h["kind"] != "멀리 떨어진 짝" or h["msg"] in keep_far]
    hot.sort(key=lambda h: order[h["kind"]])   # 안정 정렬: 같은 종류는 위에서 넣은 순서(이득 큰 순)
    fb = {"tiers": dict(zip(TIER_NAMES, tiers(sc))), "metrics": metrics, "detours": detours,
          "empty_rows": empty_rows, "empty_cols": empty_cols, "empty_rect": empty_rect, "far_pairs": far, "rule": rule,
          "hotspots": hot}
    if area and bb["w"] <= MAP_MAX[0] and bb["h"] <= MAP_MAX[1]:
        fb["map"], fb["map_legend"] = ascii_map(v, bb, empty_rows, empty_cols, empty_rect)
    return fb


def largest_empty_rect(bb, used):
    """감싸는 사각형 안에서 쓰이지 않은 칸으로 된 가장 큰 사각형(x, y, w, h). 히스토그램 방식 O(W·H)."""
    x0, y0, W, H = bb["x"], bb["y"], bb["w"], bb["h"]
    hist = [0] * W
    best = None
    for j in range(H):
        for i in range(W):
            hist[i] = 0 if (x0 + i, y0 + j) in used else hist[i] + 1
        stack = []
        for i in range(W + 1):
            hgt = hist[i] if i < W else 0
            start = i
            while stack and stack[-1][1] >= hgt:
                s0, h0 = stack.pop()
                a = h0 * (i - s0)
                if h0 and (best is None or a > best[2] * best[3]):
                    best = (x0 + s0, y0 + j - h0 + 1, i - s0, h0)
                start = s0
            stack.append((start, hgt))
    return best


def _bbox_cells(bb):
    return {(x, y) for x in range(bb["x"], bb["x"] + bb["w"]) for y in range(bb["y"], bb["y"] + bb["h"])}


def ascii_map(v, bb, empty_rows, empty_cols, empty_rect=None):
    """감싸는 사각형의 글자 지도. 설비 = 기호(범례), 벨트 -|, 파이프 =H, 다리 #, 막힌 칸 X, 빈 칸 .,
    빈 행·열과 가장 큰 빈 사각형은 !"""
    x0, y0, W, H = bb["x"], bb["y"], bb["w"], bb["h"]
    g = [["." for _ in range(W)] for _ in range(H)]

    def put(c, ch):
        x, y = c[0] - x0, c[1] - y0
        if 0 <= x < W and 0 <= y < H:
            g[y][x] = ch

    for c in getattr(v, "blocked", set()):
        put(c, "X")
    for r in empty_rows:
        for y in range(r["from"], r["to"] + 1):
            for x in range(x0, x0 + W):
                put((x, y), "!")
    for r in empty_cols:
        for x in range(r["from"], r["to"] + 1):
            for y in range(y0, y0 + H):
                put((x, y), "!")
    if empty_rect:
        ex, ey, ew, eh = empty_rect["rect"]
        for x in range(ex, ex + ew):
            for y in range(ey, ey + eh):
                put((x, y), "!")
    for ln in v.lines:
        path = [tuple(c) for c in ln.get("path") or []]
        for i, c in enumerate(path):
            a, b = (c, path[i + 1]) if i + 1 < len(path) else ((path[i - 1], c) if i else (c, c))
            horiz = a[1] == b[1]
            if ln["lane"] == "belt":
                put(c, "-" if horiz else "|")
            else:
                put(c, "=" if horiz else "H")
    legend, k = [], 0
    for p in v.placed.values():
        if p.m["id"] in V.CORES | {V.BUS_SEG, V.BUS_SRC}:
            ch = "@"
        elif p.m["id"] in V.BRIDGES:
            ch = "#"
        else:
            ch = SYMBOLS[k % len(SYMBOLS)]
            k += 1
            legend.append(f"{ch}={p.uid}({display_name(p)})")
        for c in p.cells:
            put(c, ch)
    head1 = "    " + "".join(str((x0 + i) // 10 % 10) if (x0 + i) % 10 == 0 else " " for i in range(W))
    head2 = "    " + "".join(str((x0 + i) % 10) for i in range(W))
    rows = [head1.rstrip(), head2] + [f"{y0 + j:>3} " + "".join(r) for j, r in enumerate(g)]
    legend = ["@=코어·창고 라인", "#=다리", "-|=벨트", "=H=파이프", "X=막힌 칸", ".=빈 칸", "!=빈 행·열·가장 큰 빈 사각형"] + legend
    return "\n".join(rows), legend


def render(fb: dict) -> list[str]:
    if not fb:
        return []
    t, m = fb["tiers"], fb["metrics"]
    L = ["층 비교(위부터 비교, 위층이 같을 때만 아래층): " + " | ".join(f"{k} {V.fmt(x)}" for k, x in t.items())]
    eff = [f"면적 {m['area']}칸(설비 {m['machine_cells']}칸, {m['area_ratio']}배)" if m["area_ratio"] else f"면적 {m['area']}칸",
           f"쓰인 칸 {m['used_cells']}(활용률 {m['utilization'] * 100:.0f}%)" if m["utilization"] is not None else "",
           f"줄 {m['line_cells']}칸(지금 포트 위치 기준 하한 {m['line_lb']}, {m['line_ratio']}배)" if m["line_ratio"] else f"줄 {m['line_cells']}칸",
           f"설비 {m['machines']}", f"다리 {m['bridges']}", f"기둥 {m['poles']}"]
    L.append("효율: " + " · ".join(e for e in eff if e))
    if fb["hotspots"]:
        L.append(f"고칠 곳 {len(fb['hotspots'])}건:")
        for h in fb["hotspots"]:
            L.append(f"  - [{h['kind']}] {h['msg']}")
    else:
        L.append("고칠 곳: 찾은 낭비 없음")
    if fb.get("map"):
        L.append("글자 지도(감싸는 사각형): " + ", ".join(fb["map_legend"]))
        L.extend(fb["map"].split("\n"))
    return L


def compare(now: dict, prev: dict, lay_now: dict, lay_prev: dict) -> list[str]:
    """이전 시도(prev)와 비교한 글."""
    tn, tp = now["score"] and tiers(now["score"]), prev["score"] and tiers(prev["score"])
    L = []
    if tn and tp:
        c = compare_tiers(tn, tp)
        first = next((i for i, (a, b) in enumerate(zip(tn, tp)) if abs(a - b) > 1e-9), None)
        verdict = {-1: "나아짐", 0: "같음", 1: "나빠짐"}[c]
        L.append(f"이전 시도와 비교: {verdict}" + (f"(처음 달라진 층: {TIER_NAMES[first]})" if first is not None else ""))
        L.append("  층 변화: " + ", ".join(f"{n} {V.fmt(b)}→{V.fmt(a)}" + (f"({'+' if a > b else ''}{V.fmt(a - b)})" if abs(a - b) > 1e-9 else "")
                                         for n, a, b in zip(TIER_NAMES, tn, tp)))
        L.append(f"  cost {V.fmt(now['score']['cost'])} (이전 {V.fmt(prev['score']['cost'])})")
    mn = {m.get("uid"): m for m in lay_now.get("machines", [])}
    mp = {m.get("uid"): m for m in lay_prev.get("machines", [])}
    moved = [f"{u} ({mp[u].get('x')},{mp[u].get('y')},{mp[u].get('rot', 0)}°)→({m.get('x')},{m.get('y')},{m.get('rot', 0)}°)"
             for u, m in mn.items() if u in mp and (m.get("x"), m.get("y"), m.get("rot", 0)) != (mp[u].get("x"), mp[u].get("y"), mp[u].get("rot", 0))]
    added = [u for u in mn if u not in mp]
    removed = [u for u in mp if u not in mn]
    if moved:
        L.append("  움직인 설비: " + ", ".join(moved))
    if added:
        L.append("  추가: " + ", ".join(added))
    if removed:
        L.append("  제거: " + ", ".join(removed))
    ln_n = {ln.get("id"): len(ln.get("path", [])) for k in ("belts", "pipes") for ln in lay_now.get(k, [])}
    ln_p = {ln.get("id"): len(ln.get("path", [])) for k in ("belts", "pipes") for ln in lay_prev.get(k, [])}
    ch = [f"{i} {ln_p[i]}→{n}" for i, n in ln_n.items() if i in ln_p and ln_p[i] != n]
    if ch:
        L.append("  길이가 바뀐 줄: " + ", ".join(ch))
    return L
