"""배치 출력: 격자 SVG, 좌표표, 건설 순서.

검증기(validate.py)의 결과를 그대로 쓴다. 검증을 통과하지 못한 배치도 그릴 수는 있지만
SVG 제목과 좌표표 맨 위에 '검증 실패'를 표시한다.

색: 설비(회색), 물류 노드(진회색), 벨트(품목별 색, 실선), 파이프(품목별 색, 굵은 반투명),
전력 기둥 범위(노란 점선), 기체 분산기 범위(안정 초록 / 산성 주황), 명회로 영역(명 하늘 / 회 보라 / 형 분홍).
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import sys
from pathlib import Path

from . import validate as V

CELL = 24
ZONE_COLOR = {"ming": "#7cc4f0", "hui": "#a78bdb", "heng": "#f08cc0", None: "#cccccc"}
ENV_COLOR = {"stable": "#5cb85c", "acid": "#f0a030"}


def item_color(item: str) -> str:
    h = int(hashlib.md5(item.encode("utf-8")).hexdigest()[:6], 16)
    hue = h % 360
    return f"hsl({hue},65%,42%)"


def esc(s) -> str:
    return html.escape(str(s))


def svg(v: V.Validator, res: dict, title: str = "") -> str:
    area = v.L.get("area", {})
    base = getattr(v, "base", None)
    W = area.get("w") or (base and base["size"]["w"]) or 1 + max([c[0] for p in v.placed.values() for c in p.cells] + [0])
    H = area.get("h") or (base and base["size"]["h"]) or 1 + max([c[1] for p in v.placed.values() for c in p.cells] + [0])
    ring = getattr(v, "ring", 0) or 0
    if base:   # 테두리까지 그린다(부지 크기 기준)
        BW, BH = base["size"]["w"], base["size"]["h"]
    else:
        BW, BH = W, H
    pad = 30
    width = max((BW + 2 * ring) * CELL + 2 * pad, 13 * (len(title) + 16))
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{(BH + 2 * ring) * CELL + 2 * pad + 20}" '
           f'font-family="sans-serif" font-size="10">',
           f'<defs><clipPath id="area"><rect x="0" y="0" width="{W * CELL}" height="{H * CELL}"/></clipPath></defs>']
    status = "검증 통과" if res["ok"] else f"검증 실패(오류 {len(res['errors'])})"
    out.append(f'<text x="{pad}" y="16" font-size="13">{esc(title)} — {esc(status)}</text>')
    out.append(f'<g transform="translate({pad + ring * CELL},{pad + 4 + ring * CELL})">')
    if ring:
        out.append(f'<rect x="{-ring * CELL}" y="{-ring * CELL}" width="{(BW + 2 * ring) * CELL}" '
                   f'height="{(BH + 2 * ring) * CELL}" fill="#eef3f8" stroke="#bbb" stroke-dasharray="4 3"/>')
        if (BW, BH) != (W, H):
            out.append(f'<rect x="0" y="0" width="{BW * CELL}" height="{BH * CELL}" fill="#f4f4f4" stroke="#bbb"/>')
    out.append(f'<rect x="0" y="0" width="{W * CELL}" height="{H * CELL}" fill="#fafafa" stroke="#999"/>')
    for x in range(W + 1):
        out.append(f'<line x1="{x * CELL}" y1="0" x2="{x * CELL}" y2="{H * CELL}" stroke="#eee"/>')
    for y in range(H + 1):
        out.append(f'<line x1="0" y1="{y * CELL}" x2="{W * CELL}" y2="{y * CELL}" stroke="#eee"/>')
    for x in range(0, W, 5):
        out.append(f'<text x="{x * CELL + 2}" y="-3" fill="#888">{x}</text>')
    for y in range(0, H, 5):
        out.append(f'<text x="-22" y="{y * CELL + 12}" fill="#888">{y}</text>')
    for c in sorted(v.blocked):
        out.append(f'<rect x="{c[0] * CELL}" y="{c[1] * CELL}" width="{CELL}" height="{CELL}" fill="#555"/>')
    # 범위(영역 안으로 잘라 그림)
    out.append('<g clip-path="url(#area)">')
    for p in v.placed.values():
        for r in p.ranges:
            x, y, w, h = r["rect"]
            if r["kind"] == "power":
                out.append(f'<rect x="{x * CELL}" y="{y * CELL}" width="{w * CELL}" height="{h * CELL}" fill="none" '
                           f'stroke="#d4b000" stroke-dasharray="4 3"/>')
            elif r["kind"] == "gas" and p.m["id"] == V.VAPORIZER:
                env = V.DISPERSER_GAS.get(p.spec.get("gas"))
                col = ENV_COLOR.get(env, "#999")
                out.append(f'<rect x="{x * CELL}" y="{y * CELL}" width="{w * CELL}" height="{h * CELL}" fill="{col}" '
                           f'fill-opacity="0.08" stroke="{col}" stroke-dasharray="6 3"/>')
    for z in getattr(v, "zones", []):
        x, y, w, h = z["rect"]
        col = ZONE_COLOR.get(z.get("kind"))
        lbl = f"{V.ENV_KO.get(z.get('kind'), '무효')} 명{z['ming']} 회{z['hui']}"
        out.append(f'<rect x="{x * CELL}" y="{y * CELL}" width="{w * CELL}" height="{h * CELL}" fill="{col}" '
                   f'fill-opacity="0.25" stroke="{col}"/>')
        out.append(f'<text x="{x * CELL + 3}" y="{(y + h) * CELL - 4}" fill="#333">{esc(lbl)}</text>')
    out.append("</g>")
    # 설비
    for p in v.placed.values():
        mid = p.m["id"]
        fill = "#ddd" if mid not in V.LOGISTIC_NODES | V.BRIDGES else "#999"
        if mid == V.POLE:
            fill = "#f3e08a"
        out.append(f'<g class="el" data-k="m:{esc(p.uid)}">')
        out.append(f'<rect x="{p.x * CELL + 1}" y="{p.y * CELL + 1}" width="{p.w * CELL - 2}" height="{p.h * CELL - 2}" '
                   f'fill="{fill}" stroke="#333" rx="3"><title>{esc(v._name(p))} {esc(", ".join(r["id"] for r in p.recipes))}</title></rect>')
        if p.w * p.h > 1:
            out.append(f'<text x="{p.x * CELL + 4}" y="{p.y * CELL + 13}" font-weight="bold">{esc(p.uid)}</text>')
            nm = (p.m.get("name_ko") or [mid])[0]
            out.append(f'<text x="{p.x * CELL + 4}" y="{p.y * CELL + 25}">{esc(nm)}</text>')
        for port in p.ports:
            cx, cy = port["cell"]
            dx, dy = V.DIRS[port["face"]]
            px = cx * CELL + CELL / 2 + dx * (CELL / 2 - 3)
            py = cy * CELL + CELL / 2 + dy * (CELL / 2 - 3)
            col = "#1a7f37" if port["dir"] == "input" else "#cf222e"
            shape = "rect" if port["lane"] == "belt" else "circle"
            if shape == "rect":
                out.append(f'<rect x="{px - 3}" y="{py - 3}" width="6" height="6" fill="{col}"/>')
            else:
                out.append(f'<circle cx="{px}" cy="{py}" r="3.5" fill="{col}"/>')
        out.append("</g>")
    # 벨트·파이프
    for ln in v.lines:
        if not ln.get("path"):
            continue
        col = item_color(ln["item"] or "?")
        out.append(f'<g class="el" data-k="l:{esc(ln["id"])}">')
        pts = " ".join(f"{c[0] * CELL + CELL / 2},{c[1] * CELL + CELL / 2}" for c in ln["path"])
        width = 4 if ln["lane"] == "belt" else 8
        op = 0.9 if ln["lane"] == "belt" else 0.55
        if len(ln["path"]) == 1:
            c = ln["path"][0]
            out.append(f'<circle cx="{c[0] * CELL + CELL / 2}" cy="{c[1] * CELL + CELL / 2}" r="{width}" fill="{col}" '
                       f'opacity="{op}"><title>{esc(ln["id"])}: {esc(ln["item"])}</title></circle>')
        else:
            out.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="{width}" '
                       f'stroke-linecap="round" stroke-linejoin="round" opacity="{op}">'
                       f'<title>{esc(ln["id"])}: {esc(ln["item"])}</title></polyline>')
            a, b = ln["path"][-2], ln["path"][-1]
            ex, ey = b[0] * CELL + CELL / 2, b[1] * CELL + CELL / 2
            dx, dy = b[0] - a[0], b[1] - a[1]
            out.append(f'<polygon points="{ex + dx * 6},{ey + dy * 6} {ex - dy * 5},{ey + dx * 5} {ex + dy * 5},{ey - dx * 5}" '
                       f'fill="{col}"/>')
        out.append("</g>")
    # 오류 위치 표시
    bad = {e["where"] for e in res["errors"]}
    for p in v.placed.values():
        if p.uid in bad:
            out.append(f'<rect x="{p.x * CELL}" y="{p.y * CELL}" width="{p.w * CELL}" height="{p.h * CELL}" fill="none" '
                       f'stroke="#e00" stroke-width="3"/>')
    out.append("</g>")
    # 범례
    items = sorted({ln["item"] for ln in v.lines if ln.get("item")})
    ly = H * CELL + pad + 18
    x = pad
    for it in items:
        out.append(f'<rect x="{x}" y="{ly - 8}" width="10" height="10" fill="{item_color(it)}"/>'
                   f'<text x="{x + 13}" y="{ly}">{esc(it)}</text>')
        x += 16 + 11 * len(it)
    out.append("</svg>")
    return "\n".join(out) + "\n"


def build_order(v: V.Validator) -> list[dict]:
    """건설 순서: 전력 기둥 → 설비(원자재 쪽부터, 흐름 순서) → 벨트·파이프(앞 공정부터) → 기체 분산기·명회로 공급."""
    order = []
    poles = [p for p in v.placed.values() if p.m["id"] == V.POLE]
    for p in poles:
        order.append({"what": "전력 기둥", "uid": p.uid, "at": (p.x, p.y)})
    # 흐름 깊이: 외부 공급에서 몇 단계 떨어졌는지
    depth = {}
    for _ in range(len(v.placed) + 1):
        changed = False
        for ln in v.lines:
            src, dst = ln.get("src"), ln.get("dst")
            d0 = 0 if src in ("external", None) else depth.get(src[0].uid, 0)
            if isinstance(dst, tuple):
                d = d0 + 1
                if depth.get(dst[0].uid, -1) < d and d <= len(v.placed):
                    depth[dst[0].uid] = d
                    changed = True
        if not changed:
            break
    machines = [p for p in v.placed.values() if p.m["id"] != V.POLE]
    machines.sort(key=lambda p: (depth.get(p.uid, 0), p.y, p.x))
    for p in machines:
        rec = ", ".join(r["id"] for r in p.recipes)
        extra = f", 모드 {p.spec.get('mode')}" if p.spec.get("mode") else ""
        extra += f", 기체 {p.spec['gas']}" if p.spec.get("gas") else ""
        extra += f", 통과 속도 {p.spec['rate']} PPM" if p.spec.get("rate") else ""
        order.append({"what": (p.m.get("name_ko") or [p.m["id"]])[0], "uid": p.uid, "at": (p.x, p.y),
                      "rot": p.rot, "recipe": rec, "extra": extra})
    lines = sorted((ln for ln in v.lines if ln.get("path")),
                   key=lambda ln: depth.get(ln["src"][0].uid, 0) if isinstance(ln.get("src"), tuple) else -1)
    for ln in lines:
        order.append({"what": "벨트" if ln["lane"] == "belt" else "파이프", "uid": ln["id"], "item": ln["item"],
                      "from": ln["path"][0], "to": ln["path"][-1], "len": len(ln["path"])})
    return order


def table(v: V.Validator, res: dict) -> str:
    L = ["검증 통과" if res["ok"] else f"**검증 실패: 오류 {len(res['errors'])}건** (아래 좌표는 참고용)", "",
         "| uid | 설비 | IP id | x | y | 회전 | 크기 | 레시피 | 가동률 |", "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for m in res["report"].get("machines", []):
        L.append(f"| {m['uid']} | {m['name'].split('[')[0]} | {m['id']} | {m['x']} | {m['y']} | {m['rot']} | {m['w']}×{m['h']} | "
                 f"{', '.join(m['recipe']) or '-'} | {m['util'] * 100:.0f}% |")
    L += ["", "| 벨트/파이프 | 품목 | 유량 PPM | 상한 | 길이(칸) | 시작 → 끝 |", "| --- | --- | --- | --- | --- | --- |"]
    paths = {ln["id"]: ln["path"] for ln in v.lines}
    for r in res["report"].get("lines", []):
        p = paths.get(r["id"]) or [None]
        L.append(f"| {r['id']} | {r['item']} | {V.fmt(r['ppm'])} | {V.fmt(r['cap'])} | {r['len']} | {p[0]} → {p[-1]} |")
    L += ["", "## 건설 순서", ""]
    for k, s in enumerate(build_order(v), 1):
        if s["what"] in ("벨트", "파이프"):
            L.append(f"{k}. {s['what']} {s['uid']} ({s['item']}): {s['from']} → {s['to']}, {s['len']}칸")
        elif s["what"] == "전력 기둥":
            L.append(f"{k}. 전력 기둥 {s['uid']} @ {s['at']}")
        else:
            L.append(f"{k}. {s['what']} {s['uid']} @ {s['at']} 회전 {s['rot']}" + (f", 레시피 {s['recipe']}" if s["recipe"] else "") + s["extra"])
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(prog="efcli render", description="배치 SVG·좌표표·건설 순서")
    ap.add_argument("layout", type=Path)
    ap.add_argument("-o", "--out", type=Path, help="출력 파일 접두어(기본: layout 파일 이름)")
    a = ap.parse_args(argv)
    layout = json.loads(a.layout.read_text(encoding="utf-8"))
    res = V.validate_layout(layout)
    v = res.pop("_validator")
    stem = a.out or a.layout.with_suffix("")
    title = layout.get("name", a.layout.stem)
    Path(f"{stem}.svg").write_text(svg(v, res, title), encoding="utf-8")
    Path(f"{stem}.md").write_text(f"# {title}\n\n" + table(v, res) + "\n## 검증 결과\n\n```\n" + V.render_text(res) + "```\n",
                                  encoding="utf-8")
    print(f"{stem}.svg, {stem}.md")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
