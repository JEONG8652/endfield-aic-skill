#!/usr/bin/env python3
"""조사용: data/recipes.json(원본 md 변환본) ↔ IndustrialPlanner 레시피 대조 보고.

IndustrialPlanner 데이터는 저장하지 않고, 차이 보고만 출력한다(명세 §5).
정식 가져오기(import_industrialplanner.py)는 Node 덤프 방식으로 따로 만든다.
이 스크립트는 TS 소스를 괄호 짝 맞추기로 읽는 근사 파서다.

아이템 이름 대응: IndustrialPlanner에는 한국어 이름이 없으므로
  1) 영문 이름으로 확인한 식물 10종을 기준점으로 두고
  2) 같은 설비·같은 시간·같은 수량 구조의 레시피 짝에서 이름 대응을 반복해 좁힌다.
대응은 '추정'이다. 게임 확인 전에는 data에 반영하지 않는다.

사용: python tools/xcheck_ip_recipes.py <IndustrialPlanner clone 경로> [--out docs/xcheck_ip_recipes.md]
"""
from __future__ import annotations

import argparse
import itertools
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# 원본 설비 이름 → IndustrialPlanner 설비 id 후보 (변형 포함)
MACHINE_MAP = {
    "정련로": ["furnance_1"], "정련로(액체)": ["furnance_1_liquid", "furnance_1"],
    "분쇄기": ["grinder_1"], "분쇄기(무릉)": ["grinder_1"],
    "부품 가공기": ["cmpt_mc_1"], "부품 가공기(무릉)": ["cmpt_mc_1"],
    "성형기": ["shaper_1"], "성형기(무릉)": ["shaper_1", "shaper_1_gas"],
    "재배기(기본)": ["planter_1"], "재배기(액체)": ["planter_1_liquid", "planter_1"],
    "씨앗추출기": ["seedcol_1"], "오염수 처리기": ["liquid_cleaner_1"],
    "장비 부품 합성기(4번 협곡)": ["winder_1"], "장비 부품 합성기(무릉)": ["winder_1"],
    "충진기(기본)": ["filling_pd_mc_1"], "충진기(액체)": ["filling_pd_mc_1_liquid"],
    "충진기(기체)": ["filling_pd_mc_1_liquid"],
    "포장기(4번 협곡)": ["tools_asm_mc_1"], "포장기(무릉)": ["tools_asm_mc_1"],
    "연마기": ["thickener_1"], "균형로": ["magic_balancer_1"],
    "반응기": ["mix_pool_1"], "확장 반응기": ["mix_pool_2"], "천화로": ["xiranite_oven_1"],
    "분해기": ["dismantler_1"], "정제기": ["liquid_purifier_1", "liquid_purifier_1_gas"],
    "액체-기체 전환기": ["transmuter_1_gastrans", "transmuter_1_liquidtrans"],
    "고체-기체 전환기": ["transmuter_2_gastrans", "transmuter_2_solidtrans"],
    "기체 반응로": ["gas_reactor_1"],
}

# 영문 이름(IndustrialPlanner en-us)으로 확인한 기준점
SEED = {
    "메밀꽃": "item_plant_moss_1",       # Buckflower
    "시트론": "item_plant_moss_2",       # Citrome
    "샌드리프": "item_plant_moss_3",     # Sandleaf
    "아케톤": "item_plant_bbflower_1",   # Aketine
    "금초": "item_plant_grass_1",        # Jincao
    "야침": "item_plant_grass_2",        # Yazhen
    "회보리": "item_plant_sp_1",         # Reed Rye
    "쓴맛 나는 고추": "item_plant_sp_2", # Tartpepper
    "홍옥 인삼": "item_plant_sp_3",      # Redjade Ginseng
    "금석벼": "item_plant_sp_4",         # Amber Rice
}


def object_literals(src: str):
    """`{ ... id: "..." ... }` 형태의 최상위 객체 리터럴을 괄호 짝으로 잘라낸다."""
    for m in re.finditer(r"\{\s*id:\s*\"", src):
        start, depth, i = m.start(), 0, m.start()
        in_str = None
        while i < len(src):
            ch = src[i]
            if in_str:
                if ch == "\\":
                    i += 1
                elif ch == in_str:
                    in_str = None
            elif ch in "\"'`":
                in_str = ch
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    yield src[start:i + 1]
                    break
            i += 1


def flows(s: str):
    return [(a, float(b)) for a, b in re.findall(r'itemId:\s*"([^"]+)",\s*amount:\s*([\d.]+)', s)]


def load_ip_recipes(ip_root: Path):
    src = (ip_root / "src/registry/recipe-definition.ts").read_text(encoding="utf-8")
    out = {}
    for body in object_literals(src):
        mid = re.search(r'machineId:\s*"([^"]+)"', body)
        rid = re.match(r'\{\s*id:\s*"([^"]+)"', body).group(1)
        t = re.search(r"durationSeconds:\s*([\d.]+)", body)
        i = re.search(r"inputs:\s*\[(.*?)\]", body, re.S)
        o = re.search(r"outputs:\s*\[(.*?)\]", body, re.S)
        if not mid or rid in out:
            continue
        out[rid] = dict(id=rid, machine=mid.group(1), t=float(t.group(1)) if t else None,
                        ins=flows(i.group(1)) if i else [], outs=flows(o.group(1)) if o else [])
    return list(out.values())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("ip_root", type=Path)
    ap.add_argument("--out", type=Path, default=ROOT / "docs" / "xcheck_ip_recipes.md")
    args = ap.parse_args(argv)

    md = [r for r in json.loads((ROOT / "data/recipes.json").read_text(encoding="utf-8"))["recipes"] if r["kind"] == "craft"]
    ipr = [x for x in load_ip_recipes(args.ip_root) if "internal" not in x["id"]]
    commit = subprocess.run(["git", "-C", str(args.ip_root), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()

    fwd, rev = dict(SEED), {v: k for k, v in SEED.items()}

    def side(r):
        return [(i["item"], i["qty"]) for i in r["inputs"]], [(o["item"], o["qty"]) for o in r["outputs"]]

    def pairings(a, b):
        if len(a) != len(b):
            return []
        return [list(zip([x[0] for x in a], [y[0] for y in p])) for p in itertools.permutations(b)
                if all(x[1] == y[1] for x, y in zip(a, p))]

    def consistent(pairs):
        return all(fwd.get(k, v) == v and rev.get(v, k) == k for k, v in pairs)

    def options(r):
        ins, outs = side(r)
        res = []
        for x in ipr:
            if x["machine"] not in MACHINE_MAP.get(r["machine"], []) or x["t"] != r["time_s"]:
                continue
            for pi in pairings(ins, x["ins"]):
                for po in pairings(outs, x["outs"]):
                    if consistent(pi + po):
                        res.append((x, pi + po))
        return res

    changed = True
    while changed:
        changed = False
        for r in md:
            o = options(r)
            if not o:
                continue
            common = set(o[0][1])
            for _, p in o[1:]:
                common &= set(p)
            for k, v in common:
                if k not in fwd and v not in rev:
                    fwd[k], rev[v] = v, k
                    changed = True

    matched, exact, amb, none = set(), [], [], []
    for r in md:
        o = options(r)
        full = [(x, p) for x, p in o if all(fwd.get(k) == v for k, v in p)]
        if len(full) == 1:
            exact.append(r)
            matched.add(full[0][0]["id"])
        elif o:  # 구조는 맞지만 이름 대응이 대칭이라 하나로 못 정함(내용은 일치)
            amb.append((r, o))
            matched.update(x["id"] for x, _ in o)
        else:
            none.append(r)

    def tr(lst):
        return " + ".join(f"{rev.get(a, a)} {q:g}" for a, q in lst) or "-"

    mapped = {m for v in MACHINE_MAP.values() for m in v}
    ip_only = [x for x in ipr if x["machine"] in mapped and x["id"] not in matched]

    L = [f"# 원본 레시피 ↔ IndustrialPlanner 대조 (IP 커밋 `{commit[:7]}`)", "",
         f"- 원본 제작 레시피 {len(md)}건: 완전 일치 {len(exact)}, 대칭이라 짝 미확정(내용은 일치) {len(amb)}, "
         f"IP에 같은 구조 없음 {len(none)}",
         f"- IP 레시피 중 원본에 짝이 없는 것(대응 설비 한정): {len(ip_only)}",
         f"- 추정된 아이템 이름 대응: {len(fwd)}개 (기준점 {len(SEED)}개는 영문 이름으로 확인)", "",
         "## 원본에만 있거나 IP와 수치가 다른 레시피", ""]
    for r in none:
        ins, outs = side(r)
        L.append(f"- L{r['source_line']} {r['machine']}: {tr(ins)} → {tr(outs)} ({r['time_s']:g}초)")
    L += ["", "## IP에만 있는 레시피 (원본 이름으로 바꿀 수 있는 것은 바꿔 표시)", ""]
    for x in ip_only:
        L.append(f"- `{x['machine']}` `{x['id']}`: {tr(x['ins'])} → {tr(x['outs'])} ({x['t']:g}초)")
    L += ["", "## 추정 이름 대응", "", "| 원본 이름 | IP id |", "| --- | --- |"]
    L += [f"| {k} | `{v}` |" for k, v in sorted(fwd.items())]
    args.out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"exact {len(exact)} / ambiguous {len(amb)} / md-only {len(none)} / ip-only {len(ip_only)} / names {len(fwd)} → {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
