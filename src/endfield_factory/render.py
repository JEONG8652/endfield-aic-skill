"""배치 출력: 격자 SVG, 좌표표, 건설 순서.

검증기(validate.py)의 결과를 그대로 쓴다. 검증을 통과하지 못한 배치도 그릴 수는 있지만
SVG 제목과 좌표표 맨 위에 '검증 실패'를 표시한다.

그림:
- 설비: 분류(기초 생산·고급 제조·자원·전력·창고·물류)별 색 상자, uid와 이름. 1칸 물류 설비는 글자 기호.
- 포트: 설비 가장자리의 삼각형. 입력(초록)은 안쪽, 출력(빨강)은 바깥을 가리킨다. 파이프 포트는 파란 테두리.
  연결되지 않은 포트는 흐리게.
- 벨트(좁은 줄, 어두운 테두리)·파이프(넓은 줄, 밝은 테두리): 품목별 색. 출발 설비의 포트 면에서 시작해 도착 설비의 포트
  면에서 끝나므로, 1칸짜리 줄도 여러 칸 줄과 같은 모양이고 화살촉이 설비에 닿는다. 줄 위 흰 꺾쇠가 흐름 방향.
- 암관: 입구·출구 이름과 link를 적고, 같은 link의 입구↔출구를 점선으로 잇는다. 자연채취 출구는 "자연채취 품목 PPM"(그 출구에서 나와야 하는 양)을 적는다.
- 누르면(브라우저에서 SVG를 열거나 guide 페이지에서) 설비·줄 정보 상자가 뜬다. 스크립트가 없는 뷰어에서는 마우스를
  올리면 같은 내용이 풍선 도움말로 보인다.
- 전력 기둥 범위(노란 점선), 기체 분산기 범위(안정 초록 / 산성 주황), 명회로 영역(명 하늘 / 회 보라 / 형 분홍).
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import math
import sys
from pathlib import Path

from . import validate as V

CELL = 24
ZONE_COLOR = {"ming": "#7cc4f0", "hui": "#a78bdb", "heng": "#f08cc0", None: "#cccccc"}
ENV_COLOR = {"stable": "#5cb85c", "acid": "#f0a030"}
# 설비 분류(ui_group)별 (채움, 테두리)
CAT_COLOR = {
    "basicProduction": ("#dce9f7", "#4a78a8"),
    "advancedManufacturing": ("#e8e0f6", "#6b52a3"),
    "resourcePower": ("#fbf0d0", "#a8831c"),
    "warehouse": ("#d9f0e2", "#2f8a5b"),
    "agriculture": ("#e3f2d0", "#5f8f2a"),
    "beltLogistics": ("#cfd5dc", "#4f5a66"),
    "pipeLogistics": ("#cfe4ef", "#3a7391"),
}
CAT_KO = {"basicProduction": "기초 생산", "advancedManufacturing": "고급 제조", "resourcePower": "자원·전력",
          "warehouse": "창고·암관", "beltLogistics": "벨트 물류", "pipeLogistics": "파이프 물류"}
# 데이터에 한국어 이름이 없는 암관(그림 표시용)
CONDUIT_NAME = {"udpipe_loader_1": "암관 입구", "udpipe_loader_2": "다중 암관 입구",
                "udpipe_unloader_1": "암관 출구", "udpipe_unloader_2": "다중 암관 출구"}
NODE_SYMBOL = {"log_splitter": "분", "pipe_splitter": "분", "log_converger": "합", "pipe_converger": "합",
               "log_connector": "+", "pipe_connector": "+", "log_admission": "C", "pipe_admission": "C"}
PORT_IN, PORT_OUT, PIPE_RING = "#1a7f37", "#cf222e", "#0b5cad"


def item_color(item: str) -> str:
    h = int(hashlib.md5(item.encode("utf-8")).hexdigest()[:6], 16)
    hue = h % 360
    return f"hsl({hue},65%,42%)"


def esc(s) -> str:
    return html.escape(str(s))


def display_name(p) -> str:
    return CONDUIT_NAME.get(p.m["id"]) or (p.m.get("name_ko") or [p.m.get("name_en") or p.m["id"]])[0]


def _fit(text: str, px: float, size: float = 10) -> str:
    """대략 글자 폭(한글 ≈ size, 그 밖 ≈ 0.6·size)으로 px 안에 맞게 줄인다."""
    out, w = "", 0.0
    for ch in text:
        cw = size if ord(ch) > 0x2e80 else size * 0.6
        if w + cw > px:
            return out[:-1] + "…" if out else ""
        out += ch
        w += cw
    return out


def _label(text: str, px: float, sizes=(10, 9, 8)):
    """px 안에 다 들어가는 가장 큰 글자 크기를 고르고, 그래도 넘치면 가장 작은 크기로 줄인다."""
    for sz in sizes:
        if _fit(text, px, sz) == text:
            return text, sz
    return _fit(text, px, sizes[-1]), sizes[-1]


def _f(x: float) -> str:
    return f"{x:.1f}".rstrip("0").rstrip(".")


def _center(c):
    return (c[0] * CELL + CELL / 2, c[1] * CELL + CELL / 2)


def _edge(port):
    """포트가 있는 설비 면의 가운데 점(설비와 바깥 칸의 경계)."""
    cx, cy = _center(port["cell"])
    dx, dy = V.DIRS[port["face"]]
    return (cx + dx * CELL / 2, cy + dy * CELL / 2)


def _line_points(ln):
    """줄을 그릴 점들: 출발 포트 면 → 칸 가운데들 → 도착 포트 면. 외부 끝은 반 칸 늘린다."""
    path = [tuple(c) for c in ln["path"]]
    pts = [_center(c) for c in path]
    src, dst = ln.get("src"), ln.get("dst")
    if isinstance(src, tuple):
        pts.insert(0, _edge(src[0].ports[src[1]]))
    elif len(path) > 1:
        (ax, ay), (bx, by) = pts[0], pts[1]
        pts.insert(0, (ax - (bx - ax) / 2, ay - (by - ay) / 2))
    if isinstance(dst, tuple):
        pts.append(_edge(dst[0].ports[dst[1]]))
    elif len(pts) > 1:
        (ax, ay), (bx, by) = pts[-2], pts[-1]
        pts.append((bx + (bx - ax) / 2, by + (by - ay) / 2))
    # 같은 점·일직선 가운데 점은 뺀다
    clean = []
    for q in pts:
        if clean and math.dist(clean[-1], q) < 0.01:
            continue
        if len(clean) >= 2:
            (ax, ay), (bx, by) = clean[-2], clean[-1]
            if abs((bx - ax) * (q[1] - by) - (by - ay) * (q[0] - bx)) < 0.01 and (bx - ax) * (q[0] - bx) + (by - ay) * (q[1] - by) > 0:
                clean[-1] = q
                continue
        clean.append(q)
    return clean


def _poly(pts) -> str:
    return " ".join(f"{_f(x)},{_f(y)}" for x, y in pts)


def _arrow(tip, d, size):
    """tip 에 끝이 닿는 화살촉(방향 d 는 단위 벡터)."""
    (tx, ty), (dx, dy) = tip, d
    bx, by = tx - dx * size * 1.3, ty - dy * size * 1.3
    return _poly([(tx, ty), (bx - dy * size, by + dx * size), (bx + dy * size, by - dx * size)])


def _chevron(c, d, s=3.2):
    (x, y), (dx, dy) = c, d
    return _poly([(x - dx * s - dy * s, y - dy * s + dx * s), (x + dx * s * 0.6, y + dy * s * 0.6),
                  (x - dx * s + dy * s, y - dy * s - dx * s)])


def _unit(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy) or 1.0
    return dx / n, dy / n


def _port_mark(port, used: bool) -> str:
    ex, ey = _edge(port)
    dx, dy = V.DIRS[port["face"]]
    s = 5.0
    if port["dir"] == "input":      # 안쪽을 가리킴: 밑변은 면 위, 꼭짓점은 설비 안
        tip, base = (ex - dx * s * 1.2, ey - dy * s * 1.2), (ex, ey)
    else:                           # 바깥을 가리킴: 밑변은 설비 안, 꼭짓점은 면 위
        tip, base = (ex, ey), (ex - dx * s * 1.2, ey - dy * s * 1.2)
    pts = [tip, (base[0] - dy * s, base[1] + dx * s), (base[0] + dy * s, base[1] - dx * s)]
    col = PORT_IN if port["dir"] == "input" else PORT_OUT
    ring = PIPE_RING if port["lane"] == "pipe" else "#fff"
    op = "1" if used else "0.4"
    return (f'<polygon points="{_poly(pts)}" fill="{col}" stroke="{ring}" stroke-width="{1.6 if port["lane"] == "pipe" else 1}" '
            f'stroke-linejoin="round" opacity="{op}"/>')


def _out_badge(port, items: dict, max_px: float) -> str:
    """코어 출력 포트 바로 안쪽에 꺼내는 품목·양 딱지(품목 색 테두리). 서·동 면은 가로, 북·남 면은 세로로 쓴다."""
    ex, ey = _edge(port)
    dx, dy = V.DIRS[port["face"]]
    txt, sz = _label(" · ".join(f"{it} {V.fmt(f)}" for it, f in items.items()), max_px - 8, (9, 8, 7))
    col = item_color(next(iter(items)))
    w, h = min(max_px, len(txt) * sz * 0.95 + 8), sz + 5
    ix, iy = ex - dx * 8, ey - dy * 8                    # 포트 삼각형 안쪽에서 시작
    if dx:          # 서·동: 가로 딱지, 면에서 안쪽으로 뻗음
        x = ix - w if dx > 0 else ix
        rect = (x, iy - h / 2, w, h)
        tf = ""
    else:           # 북·남: 세로 딱지
        y = iy - w if dy > 0 else iy
        rect = (ix - h / 2, y, h, w)
        tf = f' transform="rotate(90 {_f(ix)} {_f(y + w / 2)})"'
    rx, ry, rw, rh = rect
    cx, cy = rx + rw / 2, ry + rh / 2
    t_x, t_y = (cx, cy + sz / 2 - 1) if dx else (ix, y + w / 2 + sz / 2 - 1)
    return (f'<rect class="lbl" x="{_f(rx)}" y="{_f(ry)}" width="{_f(rw)}" height="{_f(rh)}" rx="3" fill="#fff" '
            f'fill-opacity=".92" stroke="{col}" stroke-width="1.5"/>'
            f'<text class="lbl" x="{_f(t_x)}" y="{_f(t_y)}" text-anchor="middle" font-size="{sz}" fill="#222"{tf}>{esc(txt)}</text>')


def _info_attr(lines) -> str:
    # XML 속성 값의 줄바꿈은 공백이 되므로 문자 참조로 적는다
    return esc("\n".join(str(x) for x in lines if x)).replace("\n", "&#10;")


INFO_SCRIPT = """<script><![CDATA[
(function(){
  var svg=document.currentScript&&document.currentScript.closest?document.currentScript.closest('svg'):document.querySelector('svg');
  if(!svg) return;
  var box=svg.querySelector('.ef-info'), bg=box.querySelector('rect'), tx=box.querySelector('text'), sel=null;
  function hide(){ box.setAttribute('visibility','hidden'); if(sel){sel.classList.remove('sel'); sel=null;} }
  function show(g){
    if(sel) sel.classList.remove('sel'); sel=g; g.classList.add('sel');
    while(tx.firstChild) tx.removeChild(tx.firstChild);
    g.getAttribute('data-info').split('\\n').forEach(function(s,i){
      var t=document.createElementNS('http://www.w3.org/2000/svg','tspan');
      t.setAttribute('x',10); t.setAttribute('dy',i?16:0); if(!i) t.setAttribute('font-weight','bold');
      t.textContent=s; tx.appendChild(t); });
    box.setAttribute('visibility','visible');
    var w=tx.getBBox().width+20, h=tx.getBBox().height+14; bg.setAttribute('width',w); bg.setAttribute('height',h);
    var b=g.getBBox(), W=+svg.getAttribute('data-w'), H=+svg.getAttribute('data-h');
    var x=b.x+b.width+8, y=b.y;
    if(x+w>W) x=Math.max(b.x-w-8, -24); if(y+h>H) y=Math.max(H-h, -24);
    box.setAttribute('transform','translate('+x+','+y+')');
  }
  svg.addEventListener('click',function(e){
    var g=e.target.closest&&e.target.closest('.el');
    if(g&&g.getAttribute('data-info')){ if(g===sel) hide(); else show(g); } else hide();
  });
})();
]]></script>"""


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
    pad = 34
    rep = res.get("report", {})
    util = {m["uid"]: m for m in rep.get("machines", [])}
    lrep = {r["id"]: r for r in rep.get("lines", [])}
    used = getattr(v, "port_used", set())
    width = max((BW + 2 * ring) * CELL + 2 * pad, 13 * (len(title) + 16), 560)
    # 범례(줄 바꿈 포함)를 먼저 만들어 높이를 정한다
    legend, lx, row = [], pad, 0
    def put(w_px, body):
        nonlocal lx, row
        if lx + w_px > width - pad and lx > pad:
            lx, row = pad, row + 1
        legend.append((lx, row, body))
        lx += w_px
    for it in sorted({ln["item"] for ln in v.lines if ln.get("item")}):
        put(22 + 11 * len(it), lambda x, y, it=it: f'<rect x="{x}" y="{y - 9}" width="12" height="12" rx="2" fill="{item_color(it)}"/>'
            f'<text x="{x + 16}" y="{y + 1}">{esc(it)}</text>')
    lx, row = pad, row + 1
    key = [
        (96, lambda x, y: f'<polyline points="{x},{y - 3} {x + 30},{y - 3}" stroke="#333" stroke-width="7" stroke-linecap="round"/>'
             f'<polyline points="{x},{y - 3} {x + 30},{y - 3}" stroke="#888" stroke-width="4.5" stroke-linecap="round"/>'
             f'<text x="{x + 38}" y="{y + 1}">벨트</text>'),
        (104, lambda x, y: f'<polyline points="{x},{y - 3} {x + 30},{y - 3}" stroke="#7d8b96" stroke-width="12" stroke-linecap="round" opacity=".55"/>'
              f'<polyline points="{x},{y - 3} {x + 30},{y - 3}" stroke="#888" stroke-width="7" stroke-linecap="round"/>'
              f'<text x="{x + 40}" y="{y + 1}">파이프</text>'),
        (112, lambda x, y: f'<polygon points="{x},{y - 9} {x + 9},{y - 3} {x},{y + 3}" fill="{PORT_IN}"/>'
              f'<text x="{x + 14}" y="{y + 1}">입력 포트</text>'),
        (112, lambda x, y: f'<polygon points="{x},{y - 9} {x + 9},{y - 3} {x},{y + 3}" fill="{PORT_OUT}"/>'
              f'<text x="{x + 14}" y="{y + 1}">출력 포트</text>'),
        (150, lambda x, y: f'<polygon points="{x},{y - 9} {x + 9},{y - 3} {x},{y + 3}" fill="#999" stroke="{PIPE_RING}" stroke-width="1.6"/>'
              f'<text x="{x + 14}" y="{y + 1}">파이프 포트(파란 테)</text>'),
    ]
    for w_px, body in key:
        put(w_px, body)
    cats = sorted({p.m.get("ui_group") for p in v.placed.values()} & set(CAT_KO))
    for c in cats:
        f, st = CAT_COLOR[c]
        put(26 + 11 * len(CAT_KO[c]), lambda x, y, f=f, st=st, c=c: f'<rect x="{x}" y="{y - 9}" width="14" height="12" rx="3" fill="{f}" stroke="{st}"/>'
            f'<text x="{x + 18}" y="{y + 1}">{CAT_KO[c]}</text>')
    put(260, lambda x, y: f'<text x="{x}" y="{y + 1}" fill="#666">설비·줄을 누르면 정보가 나옵니다(브라우저)</text>')
    map_h = (BH + 2 * ring) * CELL
    height = map_h + 2 * pad + 24 + (row + 1) * 18
    gx, gy = pad + ring * CELL, pad + 10 + ring * CELL
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
           f'font-family="system-ui,\'Malgun Gothic\',\'Apple SD Gothic Neo\',sans-serif" font-size="10" '
           f'data-w="{width - gx}" data-h="{height - gy}">',
           '<style>.el{cursor:pointer}.el:hover .hl{filter:brightness(1.07)}.el.sel .hl{stroke:#e5534b;stroke-width:2.5}'
           '.el.sel .ln{stroke:#e5534b}.lbl{pointer-events:none}</style>',
           f'<defs><clipPath id="area"><rect x="0" y="0" width="{W * CELL}" height="{H * CELL}"/></clipPath></defs>',
           f'<rect width="{width}" height="{height}" fill="#fff"/>']
    status = "검증 통과" if res["ok"] else f"검증 실패(오류 {len(res['errors'])})"
    out.append(f'<text x="{pad}" y="20" font-size="14" font-weight="bold">{esc(title)} '
               f'<tspan fill="{"#1a7f37" if res["ok"] else "#c00"}">— {esc(status)}</tspan></text>')
    out.append(f'<g transform="translate({gx},{gy})">')
    if ring:
        out.append(f'<rect x="{-ring * CELL}" y="{-ring * CELL}" width="{(BW + 2 * ring) * CELL}" '
                   f'height="{(BH + 2 * ring) * CELL}" fill="#eef3f8" stroke="#bbb" stroke-dasharray="4 3"/>')
        out.append(f'<text x="{-ring * CELL + 4}" y="{-ring * CELL + 12}" fill="#8a99a8">테두리</text>')
        if (BW, BH) != (W, H):
            out.append(f'<rect x="0" y="0" width="{BW * CELL}" height="{BH * CELL}" fill="#f4f4f4" stroke="#bbb"/>')
    out.append(f'<rect x="0" y="0" width="{W * CELL}" height="{H * CELL}" fill="#fbfbfb" stroke="#999"/>')
    for x in range(W + 1):
        out.append(f'<line x1="{x * CELL}" y1="0" x2="{x * CELL}" y2="{H * CELL}" stroke="{"#e2e2e2" if x % 5 == 0 else "#f0f0f0"}"/>')
    for y in range(H + 1):
        out.append(f'<line x1="0" y1="{y * CELL}" x2="{W * CELL}" y2="{y * CELL}" stroke="{"#e2e2e2" if y % 5 == 0 else "#f0f0f0"}"/>')
    for x in range(0, W, 5):
        out.append(f'<text x="{x * CELL + 2}" y="-4" fill="#999">{x}</text>')
    for y in range(0, H, 5):
        out.append(f'<text x="-4" y="{y * CELL + 12}" fill="#999" text-anchor="end">{y}</text>')
    for c in sorted(v.blocked):
        out.append(f'<rect x="{c[0] * CELL}" y="{c[1] * CELL}" width="{CELL}" height="{CELL}" fill="#5b5f66"/>')
    # 범위(영역 안으로 잘라 그림)
    out.append('<g clip-path="url(#area)">')
    for p in v.placed.values():
        for r in p.ranges:
            x, y, w, h = r["rect"]
            if r["kind"] == "power":
                out.append(f'<rect x="{x * CELL}" y="{y * CELL}" width="{w * CELL}" height="{h * CELL}" fill="#f5d000" '
                           f'fill-opacity="0.04" stroke="#d4b000" stroke-dasharray="4 3"/>')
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
    # 거점 안 암관 짝: 입구 ↔ 출구 점선
    for key_, ch in sorted(getattr(v, "channels", {}).items()):
        for a in ch.get("in", []):
            for b in ch.get("out", []):
                (ax, ay), (bx, by) = _center((a.x + (a.w - 1) / 2, a.y + (a.h - 1) / 2)), _center((b.x + (b.w - 1) / 2, b.y + (b.h - 1) / 2))
                mx, my = (ax + bx) / 2, (ay + by) / 2 - 0.15 * math.hypot(bx - ax, by - ay)
                out.append(f'<path d="M{_f(ax)},{_f(ay)} Q{_f(mx)},{_f(my)} {_f(bx)},{_f(by)}" fill="none" stroke="#6b52a3" '
                           f'stroke-width="2" stroke-dasharray="6 4" opacity=".7"/>')
                out.append(f'<text class="lbl" x="{_f(mx)}" y="{_f((ay + by) / 2 - 0.08 * math.hypot(bx - ax, by - ay) - 3)}" '
                           f'text-anchor="middle" fill="#6b52a3" font-weight="bold">암관 {esc(key_)}</text>')
    natural = set(id(p) for p in getattr(v, "natural_out", []))
    # 설비
    for p in v.placed.values():
        mid = p.m["id"]
        fill, stroke = CAT_COLOR.get(p.m.get("ui_group"), ("#e4e4e4", "#666"))
        if mid == V.POLE:
            fill, stroke = "#f7e7a1", "#a8831c"
        elif mid in V.CORES:
            fill, stroke = "#bfe5cf", "#1f6e45"
        nm = display_name(p)
        info = [f"{nm} [{p.uid}]", f"IP id {mid} · {p.w}×{p.h}칸 · 위치 ({p.x}, {p.y}) 회전 {p.rot}°"]
        if p.recipes:
            info.append("레시피: " + ", ".join(r["id"] for r in p.recipes))
        if p.uid in util and p.recipes:
            info.append(f"가동률 {util[p.uid]['util'] * 100:.0f}%")
        if p.m.get("requires_power") and p.m.get("power"):
            info.append(f"전력 {V.fmt(p.m['power'])}")
        link = p.spec.get("link")
        tag = ""
        if mid in V.CONDUIT_IN | V.CONDUIT_OUT:
            if id(p) in natural:
                # 칸이 좁아 둘째 줄에 "자연채취 품목", 셋째 줄에 나와야 하는 PPM
                flow = getattr(v, "flow", {})
                outs = v.by_src.get(p.uid, [])
                if outs:
                    nm = "·".join(dict.fromkeys(ln["item"] for ln in outs))    # 첫 줄 uid 가 "자연채취N"
                    tag = f"{V.fmt(sum(flow.get(ln['id'], 0.0) for ln in outs))} PPM"
                else:
                    tag = "자연채취"
                info.append("자연채취 출구: 바깥(기체 수집기·물)에서 들어옴, 짝 없음. 이 출구에서 나와야 하는 양:"
                            + (natural_ppm(v, p) or " 줄 없음"))
            elif link == V.NODE_LINK:
                tag = "→ 정수 노드" if mid in V.CONDUIT_IN else "정수 노드 →"
                info.append(f"정수 노드와 연결({'오염수 보냄' if mid in V.CONDUIT_IN else '양정 폐액 받음'})")
            elif link:
                tag = f"→ {link}" if mid in V.CONDUIT_IN else f"{link} →"
                info.append(f"암관 link '{link}': 같은 link의 {'출구' if mid in V.CONDUIT_IN else '입구'}와 이어짐")
        outs_here = port_outputs(v, p) if mid == V.WH_OUT or mid in V.CORES else []
        if mid == V.WH_OUT:
            info.append("창고에서 꺼내는 품목: " + (outputs_text(v, p) or "줄 없음"))
            if outs_here:       # 테두리를 꺼내는 품목 색(줄 색과 같음)으로
                stroke = item_color(next(iter(outs_here[0][2])))
        elif outs_here:
            info.append("출력 포트(창고에서 꺼냄):")
            info += [f"  {nm} → " + ", ".join(f"{it} {V.fmt(f)} PPM" for it, f in d.items()) for k, nm, d in outs_here]
        for k in ("mode", "gas", "rate"):
            if p.spec.get(k) is not None and mid not in V.CONDUIT_IN | V.CONDUIT_OUT:
                info.append(f"{ {'mode': '모드', 'gas': '기체', 'rate': '통과 속도'}[k]} {p.spec[k]}")
        n_in = sum(1 for q in p.ports if q["dir"] == "input")
        n_free = sum(1 for k in range(len(p.ports)) if (p.uid, k) not in used)
        if p.ports:
            info.append(f"포트: 입력 {n_in} · 출력 {len(p.ports) - n_in}" + (f" (미연결 {n_free})" if n_free else ""))
        out.append(f'<g class="el" data-k="m:{esc(p.uid)}" data-info="{_info_attr(info)}">')
        x0, y0, pw, ph = p.x * CELL + 1.5, p.y * CELL + 1.5, p.w * CELL - 3, p.h * CELL - 3
        dash = ' stroke-dasharray="5 3"' if id(p) in natural else ""
        out.append(f'<rect class="hl" x="{_f(x0)}" y="{_f(y0)}" width="{_f(pw)}" height="{_f(ph)}" rx="4" fill="{fill}" '
                   f'stroke="{stroke}" stroke-width="1.3"{dash}><title>{esc(chr(10).join(info))}</title></rect>')
        if p.w == 1 and p.h == 1:
            sym = NODE_SYMBOL.get(mid, nm[:1])
            out.append(f'<text class="lbl" x="{_f(x0 + pw / 2)}" y="{_f(y0 + ph / 2 + 4)}" text-anchor="middle" '
                       f'font-weight="bold" font-size="11" fill="{stroke}">{esc(sym)}</text>')
        elif min(p.w, p.h) == 1:
            if mid == V.WH_OUT and outs_here:      # 창고 출력 포트: 설비 이름 대신 꺼내는 품목
                nm = "·".join(it + (f" {V.fmt(f)}" if abs(f - 30) > 1e-9 else "")   # 벨트 최대 30이 아니면 양도 적음
                              for _, _, d in outs_here for it, f in d.items())
            txt, sz = _label(nm, max(pw, ph) - 6, (9, 8, 7))
            if p.h > p.w:
                out.append(f'<text class="lbl" x="{_f(x0 + pw / 2 + 3)}" y="{_f(y0 + ph / 2)}" text-anchor="middle" font-size="{sz}" '
                           f'fill="#333" transform="rotate(90 {_f(x0 + pw / 2)} {_f(y0 + ph / 2)})">{esc(txt)}</text>')
            else:
                out.append(f'<text class="lbl" x="{_f(x0 + pw / 2)}" y="{_f(y0 + ph / 2 + 3)}" text-anchor="middle" font-size="{sz}" '
                           f'fill="#333">{esc(txt)}</text>')
        else:
            out.append(f'<text class="lbl" x="{_f(x0 + 4)}" y="{_f(y0 + 12)}" font-weight="bold" fill="{stroke}">'
                       f'{esc(_fit(p.uid, pw - 8))}</text>')
            txt, sz = _label(nm, pw - 8)
            out.append(f'<text class="lbl" x="{_f(x0 + 4)}" y="{_f(y0 + 24)}" fill="#333" font-size="{sz}">{esc(txt)}</text>')
            if tag:
                txt, sz = _label(tag, pw - 8)
                out.append(f'<text class="lbl" x="{_f(x0 + 4)}" y="{_f(y0 + 36)}" fill="#6b52a3" font-weight="bold" '
                           f'font-size="{sz}">{esc(txt)}</text>')
            elif p.recipes and ph >= 44:
                txt, sz = _label(p.recipes[0]["id"].split(":")[-1], pw - 8, (9, 8))
                out.append(f'<text class="lbl" x="{_f(x0 + 4)}" y="{_f(y0 + 36)}" fill="#666" font-size="{sz}">{esc(txt)}</text>')
        for k, port in enumerate(p.ports):
            out.append(_port_mark(port, (p.uid, k) in used))
        if mid in V.CORES:
            for k, _, d in outs_here:
                out.append(_out_badge(p.ports[k], d, p.w * CELL / 2 - 12))
        out.append("</g>")
    # 벨트·파이프
    for ln in v.lines:
        if not ln.get("path"):
            continue
        col = item_color(ln["item"] or "?")
        pts = _line_points(ln)
        belt = ln["lane"] == "belt"
        r = lrep.get(ln["id"], {})
        def end_name(e, ext_word):
            if isinstance(e, tuple):
                return f"{display_name(e[0])}[{e[0].uid}]"
            return ext_word if e == "external" else "미연결"
        info = [f"{'벨트' if belt else '파이프'} {ln['id']}: {ln['item'] or '?'}",
                (f"유량 {V.fmt(r['ppm'])} / {V.fmt(r['cap'])} PPM · " if r else "") + f"{len(ln['path'])}칸",
                f"{end_name(ln.get('src'), '외부 공급')} → {end_name(ln.get('dst'), '외부 반출')}",
                f"칸 {tuple(ln['path'][0])} → {tuple(ln['path'][-1])}"]
        out.append(f'<g class="el" data-k="l:{esc(ln["id"])}" data-info="{_info_attr(info)}"><title>{esc(chr(10).join(info))}</title>')
        if len(pts) == 1:       # 양쪽이 모두 외부인 1칸 줄(드묾): 칸 가운데 짧은 막대
            (cx, cy), = pts
            pts = [(cx - CELL / 2, cy), (cx + CELL / 2, cy)]
        d = _unit(pts[-2], pts[-1])
        ah = 4.5 if belt else 6.0
        body = pts[:-1] + [(pts[-1][0] - d[0] * ah, pts[-1][1] - d[1] * ah)]
        if belt:
            out.append(f'<polyline class="ln" points="{_poly(body)}" fill="none" stroke="#2b2f33" stroke-width="7.5" '
                       f'stroke-linecap="butt" stroke-linejoin="round" opacity=".85"/>')
            out.append(f'<polyline class="hl" points="{_poly(body)}" fill="none" stroke="{col}" stroke-width="5" '
                       f'stroke-linecap="butt" stroke-linejoin="round"/>')
        else:
            out.append(f'<polyline class="ln" points="{_poly(body)}" fill="none" stroke="#7d8b96" stroke-width="12" '
                       f'stroke-linecap="butt" stroke-linejoin="round" opacity=".55"/>')
            out.append(f'<polyline class="hl" points="{_poly(body)}" fill="none" stroke="{col}" stroke-width="7" '
                       f'stroke-linecap="butt" stroke-linejoin="round" opacity=".95"/>')
        out.append(f'<polygon points="{_arrow(pts[-1], d, ah)}" fill="{col}" stroke="{"#2b2f33" if belt else "#5c6a75"}" '
                   f'stroke-width="1" stroke-linejoin="round"/>')
        # 흐름 꺾쇠: 칸 사이마다(줄이 길면 두 칸마다)
        path = ln["path"]
        step = 1 if len(path) <= 6 else 2
        for i in range(0, len(path) - 1, step):
            a, b = _center(path[i]), _center(path[i + 1])
            out.append(f'<polyline class="lbl" points="{_chevron(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), _unit(a, b), 2.6 if belt else 3.2)}" '
                       f'fill="none" stroke="#fff" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" opacity=".95"/>')
        out.append("</g>")
    # 오류 위치 표시
    bad = {e["where"] for e in res["errors"]}
    for p in v.placed.values():
        if p.uid in bad:
            out.append(f'<rect x="{p.x * CELL}" y="{p.y * CELL}" width="{p.w * CELL}" height="{p.h * CELL}" fill="none" '
                       f'stroke="#e00" stroke-width="3" rx="4"/>')
    out.append('<g class="ef-info lbl" visibility="hidden"><rect x="0" y="0" width="10" height="10" rx="6" fill="#fff" '
               'fill-opacity=".97" stroke="#888" style="filter:drop-shadow(0 2px 4px rgba(0,0,0,.25))"/>'
               '<text x="10" y="19" font-size="12" fill="#222"></text></g>')
    out.append("</g>")
    ly0 = gy + map_h - ring * CELL + 30
    for x, rw, body in legend:
        out.append(body(x, ly0 + rw * 18))
    out.append(INFO_SCRIPT)
    out.append("</svg>")
    return "\n".join(out) + "\n"


FACE_KO = {"N": "북", "E": "동", "S": "남", "W": "서"}


def port_name(p, k) -> str:
    """포트 이름: 면 + 그 면에서 몇 번째(북·남은 서→동, 서·동은 북→남 순서). 예: 서쪽 2번."""
    port = p.ports[k]
    same = [q for q in p.ports if q["face"] == port["face"]]
    axis = 0 if port["face"] in ("N", "S") else 1
    same.sort(key=lambda q: q["cell"][axis])
    return f"{FACE_KO[port['face']]}쪽 {same.index(port) + 1}번"


def port_outputs(v: V.Validator, p) -> list:
    """창고 출력 포트·코어의 출력 포트마다 꺼내는 품목과 양: [(k, 포트 이름, {품목: PPM})], 줄이 이어진 포트만."""
    flow = getattr(v, "flow", {})
    by: dict = {}
    for ln in v.lines:
        src = ln.get("src")
        if isinstance(src, tuple) and src[0] is p and p.ports[src[1]]["dir"] == "output":
            d = by.setdefault(src[1], {})
            d[ln["item"] or "?"] = d.get(ln["item"] or "?", 0.0) + flow.get(ln["id"], 0.0)
    return [(k, port_name(p, k), d) for k, d in sorted(by.items())]


def outputs_text(v: V.Validator, p) -> str:
    """'서쪽 1번 → 품목 30 PPM; …' (창고 출력 포트는 포트가 하나라 이름을 뺀다)"""
    parts = []
    for k, nm, d in port_outputs(v, p):
        items = ", ".join(f"{it} {V.fmt(f)} PPM" for it, f in d.items())
        parts.append(items if p.m["id"] == V.WH_OUT else f"{nm} → {items}")
    return "; ".join(parts)


def natural_ppm(v: V.Validator, p) -> str:
    """자연채취 출구에서 나와야 하는 양: 품목별 나가는 줄 유량 합."""
    flow = getattr(v, "flow", {})
    by: dict = {}
    for ln in v.by_src.get(p.uid, []):
        by[ln["item"]] = by.get(ln["item"], 0.0) + flow.get(ln["id"], 0.0)
    return "".join(f" {it} {V.fmt(f)} PPM" for it, f in by.items())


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
        if p in getattr(v, "natural_out", []):
            extra += ", 자연채취:" + (natural_ppm(v, p) or " 줄 없음")
        if p.m["id"] == V.WH_OUT or p.m["id"] in V.CORES:
            txt = outputs_text(v, p)
            if txt:
                extra += ", 꺼냄: " + txt
        order.append({"what": display_name(p), "uid": p.uid, "at": (p.x, p.y),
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
