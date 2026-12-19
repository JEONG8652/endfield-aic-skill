"""게임에서 보고 따라 짓는 건설 안내서(HTML 한 파일).

  efcli guide layout.json [-o 안내서.html]

- 왼쪽: 격자 그림. 지금 단계의 설비·줄은 진하게, 지난 단계는 보통, 남은 단계는 흐리게.
- 오른쪽: 단계 목록. 전력 기둥 → 설비(공정 앞쪽부터) → 벨트·파이프(깔 칸 묶음, 브릿지 위치).
  ← → 키, 이전/다음 단추, 단계 누르기로 이동. 체크 표시는 브라우저에 저장된다.
- 좌표는 배치 왼쪽 위 칸이 (0, 0), 오른쪽이 x+, 아래가 y+. 게임에서 기준점 한 칸을 정해 세면 된다.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from . import render as R
from . import validate as V
from .helpers import FACE_KO, runs


def _faces(p, want):
    fs = []
    for port in p.ports:
        if port["dir"] == want and FACE_KO[port["face"]] not in fs:
            fs.append(FACE_KO[port["face"]])
    return "·".join(fs)


def steps(v: V.Validator) -> list[dict]:
    order = R.build_order(v)
    out = []
    bridges = {(p.x, p.y): p for p in v.placed.values() if p.m["id"] in V.BRIDGES}
    seen_bridge = set()
    lines = {ln["id"]: ln for ln in v.lines}
    for s in order:
        if s["what"] == "전력 기둥":
            p = v.placed[s["uid"]]
            out.append({"k": f"m:{p.uid}", "kind": "기둥", "title": f"전력 기둥 {p.uid}",
                        "body": [f"왼쪽 위 칸 {(p.x, p.y)}, 2×2"]})
        elif s["what"] in ("벨트", "파이프"):
            ln = lines[s["uid"]]
            body = runs(ln["path"])
            if ln["spec"].get("from") == "external":
                body.insert(0, f"외부에서 공급 {V.fmt(float(ln['spec'].get('rate', 0)))} PPM: 첫 칸 {tuple(ln['path'][0])}에 잇기")
            if ln["spec"].get("to") == "external":
                body.append(f"마지막 칸 {tuple(ln['path'][-1])}에서 밖으로")
            also = []
            for c in ln["path"]:
                if c in bridges and c not in seen_bridge:
                    seen_bridge.add(c)
                    also.append(f"m:{bridges[c].uid}")
                    body.append(f"{c}에 {'물류' if ln['lane'] == 'belt' else '파이프'} 브릿지(다른 줄과 직각 교차)")
            ppm = v.flow.get(ln["id"]) if hasattr(v, "flow") else None
            out.append({"k": f"l:{ln['id']}", "kind": s["what"],
                        "title": f"{s['what']} {ln['id']} — {ln['item']}" + (f" ({V.fmt(ppm)} PPM)" if ppm else ""),
                        "body": body, "also": also})
        elif s["uid"] in v.placed and v.placed[s["uid"]].m["id"] in V.BRIDGES:
            continue    # 브릿지는 줄 단계에서 안내
        else:
            p = v.placed[s["uid"]]
            body = [f"왼쪽 위 칸 {(p.x, p.y)}, 크기 {p.w}×{p.h} (차지 칸 x {p.x}~{p.x + p.w - 1}, y {p.y}~{p.y + p.h - 1})"]
            ins, outs = _faces(p, "input"), _faces(p, "output")
            if ins or outs:
                body.append(f"방향: 입력 포트 {ins or '-'}쪽, 출력 포트 {outs or '-'}쪽 (회전 {p.rot}°)")
            if s.get("recipe"):
                body.append(f"레시피: {s['recipe']}")
            if s.get("extra"):
                ex = s["extra"].split(", 꺼냄: ")[0].lstrip(", ")     # 꺼내는 품목은 아래 포트 설명에 적음
                if ex:
                    body.append(ex)
            mid = p.m["id"]
            if mid == V.WH_OUT:
                body.append(f"게임에서 이 포트의 출력 품목을 설정: {R.outputs_text(v, p) or '-'} (창고 입출력 라인에 붙임. "
                            "포트는 늘 30으로 내보내고, 적게 꺼낼 때는 줄의 아이템 컨트롤 포트가 양을 정함)")
            elif mid == V.WH_IN:
                body.append("받은 것을 창고로 넣음(창고 입출력 라인에 붙임)")
            elif mid in V.CORES:
                body.append("원래 있는 코어(뺄 수 없음). 입력 포트로 받은 것은 창고로, 출력 포트는 창고에서 꺼냄")
                for k, nm, d in R.port_outputs(v, p):
                    body.append(f"출력 포트 {nm}(칸 {tuple(p.ports[k]['out_cell'])} 쪽) 품목 설정: {', '.join(d)}")
            elif mid == V.STASH:
                body.append("전력이 연결되면 받은 것을 창고로 원격 전송(창고에서 받지는 못함). 생산품 1종에 저장함 1개")
            elif mid in V.CONDUIT_IN | V.CONDUIT_OUT:
                link = p.spec.get("link")
                if p in getattr(v, "natural_out", []):
                    body.append("자연채취 출구: 채집한 자원이 바깥에서 암관으로 들어옴. 바깥 입구는 따로 놓지 않음")
                elif link == V.NODE_LINK:
                    body.append("정수 노드와 잇는 암관(부지 안)")
                elif link:
                    body.append(f"암관 link '{link}': 같은 link의 {'출구' if mid in V.CONDUIT_IN else '입구'}로 유체가 건너감")
            title = f"{s['what']} {p.uid}"
            if mid == V.WH_OUT and R.port_outputs(v, p):    # 목록에서 바로 보이게 꺼내는 품목을 제목에
                title += " — " + "·".join(it for _, _, items in R.port_outputs(v, p) for it in items)
            out.append({"k": f"m:{p.uid}", "kind": "설비", "title": title, "body": body})
    # 어느 줄에도 안 나온 브릿지
    for c, p in bridges.items():
        if c not in seen_bridge:
            out.append({"k": f"m:{p.uid}", "kind": "설비", "title": f"브릿지 {p.uid}", "body": [f"칸 {c}"]})
    return out


PAGE = """<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><title>{title}</title>
<style>
body{{margin:0;font-family:system-ui,sans-serif;display:flex;height:100vh;color:#222}}
#map{{flex:1;overflow:auto;background:#fff;border-right:1px solid #ccc}}
#side{{width:420px;display:flex;flex-direction:column}}
#head{{padding:10px 12px;border-bottom:1px solid #ddd}}
#head h1{{font-size:16px;margin:0 0 6px}}
#nav button{{font-size:14px;padding:4px 12px;margin-right:6px}}
#list{{overflow:auto;flex:1;margin:0;padding:0;list-style:none}}
#list li{{padding:8px 12px;border-bottom:1px solid #eee;cursor:pointer}}
#list li.cur{{background:#fff4c2}}
#list li.done .t{{color:#888;text-decoration:line-through}}
#list .t{{font-weight:600}} #list .b{{font-size:13px;margin:4px 0 0 22px;color:#444}}
#list .b div{{margin:2px 0}}
.st{{font-size:12px;color:#666}} .bad{{color:#c00}}
.io{{font-size:13px;color:#222;margin:4px 0}} .io b{{display:inline-block;min-width:64px}}
svg .el{{transition:opacity .15s}}
svg.stepping .el{{opacity:.18}} svg.stepping .el.past{{opacity:.75}} svg.stepping .el.now{{opacity:1}}
svg .el.now .hl{{stroke:#e00;stroke-width:3}}
svg .el.now .ln{{stroke:#e00}}
</style></head><body>
<div id="map">{svg}</div>
<div id="side"><div id="head"><h1>{title}</h1>
<div class="st">{status}</div>
<div class="st">좌표: 배치 왼쪽 위 칸이 (0, 0), 오른쪽 x+, 아래 y+. ← → 키로 이동, 체크로 완료 표시.</div>
<div id="nav"><button id="prev">← 이전</button><button id="next">다음 →</button><button id="all">전체 보기</button>
<span id="pos" class="st"></span></div></div>
<ol id="list"></ol></div>
<script>
const STEPS={steps};
const KEY="efguide:{key}";
const done=new Set(JSON.parse(localStorage.getItem(KEY)||"[]"));
const svg=document.querySelector("#map svg"), list=document.getElementById("list");
let cur=-1;
STEPS.forEach((s,i)=>{{
  const li=document.createElement("li");
  li.innerHTML=`<label><input type="checkbox"> <span class="t">${{i+1}}. ${{s.title}}</span></label><div class="b">${{s.body.map(b=>`<div>${{b}}</div>`).join("")}}</div>`;
  const cb=li.querySelector("input"); cb.checked=done.has(i); li.classList.toggle("done",cb.checked);
  cb.addEventListener("click",e=>{{e.stopPropagation(); cb.checked?done.add(i):done.delete(i); li.classList.toggle("done",cb.checked);
    localStorage.setItem(KEY,JSON.stringify([...done]));}});
  li.addEventListener("click",()=>go(i)); list.appendChild(li);
}});
function go(i){{
  cur=Math.max(-1,Math.min(STEPS.length-1,i));
  const idx={{}}; STEPS.forEach((s,j)=>{{ [s.k,...(s.also||[])].forEach(k=>{{ if(!(k in idx)) idx[k]=j; }}); }});
  svg.classList.toggle("stepping",cur>=0);
  svg.querySelectorAll(".el").forEach(g=>{{const j=idx[g.dataset.k]; g.classList.toggle("now",j===cur);
    g.classList.toggle("past",j!==undefined&&j<cur);}});
  [...list.children].forEach((li,j)=>li.classList.toggle("cur",j===cur));
  if(cur>=0){{ list.children[cur].scrollIntoView({{block:"nearest"}});
    const g=svg.querySelector(`.el[data-k="${{CSS.escape(STEPS[cur].k)}}"]`); if(g&&g.scrollIntoView) g.scrollIntoView({{block:"nearest",inline:"nearest"}}); }}
  document.getElementById("pos").textContent=cur>=0?`${{cur+1}} / ${{STEPS.length}}`:`전체 ${{STEPS.length}}단계`;
}}
svg.addEventListener("click",e=>{{ const g=e.target.closest&&e.target.closest(".el"); if(!g) return;
  const j=STEPS.findIndex(s=>s.k===g.dataset.k||(s.also||[]).includes(g.dataset.k)); if(j>=0) go(j); }});
document.getElementById("prev").onclick=()=>go(cur-1);
document.getElementById("next").onclick=()=>go(cur+1);
document.getElementById("all").onclick=()=>go(-1);
document.addEventListener("keydown",e=>{{ if(e.key==="ArrowRight")go(cur+1); if(e.key==="ArrowLeft")go(cur-1); }});
go(-1);
</script></body></html>
"""


def io_summary(v: V.Validator, res: dict) -> list:
    """오른쪽 패널의 전체 입력·전체 출력(품목별 PPM).
    입력 = 창고·코어 출력 포트에서 꺼내는 양과 외부 공급 + 자연채취 출구(표시 '자연채취'),
    출력 = 창고 입력 포트·코어 입력 포트·프로토콜 저장함으로 넣는 양과 외부 반출."""
    sc = res.get("score") or {}
    flow = getattr(v, "flow", {})
    natural: dict = {}
    for p in getattr(v, "natural_out", []):
        for ln in v.by_src.get(p.uid, []):
            natural[ln["item"]] = natural.get(ln["item"], 0.0) + flow.get(ln["id"], 0.0)
    ins = [f"{k} {V.fmt(x)}/분" for k, x in (sc.get("inputs_ppm") or {}).items() if x > 1e-9]
    ins += [f"{k} {V.fmt(x)}/분(자연채취)" for k, x in sorted(natural.items()) if x > 1e-9]
    outs = [f"{k} {V.fmt(x)}/분" for k, x in (sc.get("outputs_ppm") or {}).items() if x > 1e-9]
    return [("전체 입력", ", ".join(ins) or "없음"), ("전체 출력", ", ".join(outs) or "없음")]


def guide_html(layout: dict, title: str | None = None) -> str:
    res = V.validate_layout(layout)
    v = res.pop("_validator")
    title = title or layout.get("name") or "건설 안내"
    if res["ok"]:
        status = "검증 통과"
    else:
        status = f'<span class="bad">검증 실패: 오류 {len(res["errors"])}건 — 이 배치는 그대로 지으면 안 됩니다</span>'
    status += "".join(f'<div class="io"><b>{k}</b> {R.esc(t)}</div>' for k, t in io_summary(v, res))
    st = steps(v)
    key = hashlib.md5(json.dumps(layout, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:10]
    data = json.dumps(st, ensure_ascii=False).replace("</", "<\\/")
    return PAGE.format(title=R.esc(title), svg=R.svg(v, res, title), status=status, steps=data, key=key)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="efcli guide", description="게임에서 따라 짓는 건설 안내서(HTML)")
    ap.add_argument("layout", type=Path)
    ap.add_argument("-o", "--out", type=Path)
    a = ap.parse_args(argv)
    layout = json.loads(a.layout.read_text(encoding="utf-8"))
    out = a.out or a.layout.with_suffix(".guide.html")
    out.write_text(guide_html(layout, layout.get("name") or a.layout.stem), encoding="utf-8")
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
