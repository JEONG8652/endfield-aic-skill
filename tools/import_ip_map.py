#!/usr/bin/env python3
"""IndustrialPlanner(IP) 청사진 출력용 대응표 → data/ip_map.json.

export_ip(우리 layout.json → IP 청사진 JSON)가 쓰는 세 가지 대응을 만든다.
  - bases:   지역 → IP 거점 id 기본값
  - items:   원본 md 품목 이름 → IP 품목 id (docs/xcheck_ip_recipes.md 의 대응표; 게임 대조로 검증됨)
  - recipes: 우리 레시피 id → IP 레시피 id (설비·품목·수량·시간이 같은 IP 레시피)

IP 데이터는 게임 추출이다(명세 §5): 비공개 저장소 개인용. endfield-calc 데이터는 쓰지 않는다.

사용:
  python tools/import_ip_map.py <IP clone 경로>              # tsx 로 IP 레시피 덤프
  python tools/import_ip_map.py --recipes dump.json --commit <sha>
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from xcheck_ip_recipes import MACHINE_MAP  # noqa: E402  원본 설비 이름 → IP 설비 id 후보

DUMP_TS = r"""
import { RECIPE_DEFINITIONS } from "@/registry/recipe-definition";
const strip = (k: string, v: unknown) => (typeof v === "function" ? undefined : v);
process.stdout.write(JSON.stringify(RECIPE_DEFINITIONS, strip));
"""

# 1.7 농업·식재료 품목(원본 md 2026-12-18 추가분): IP 품목 id 와 영문 이름으로 하나씩 확인한 대응
AGRI = {
    "둥근 콩": "item_corp_bean_1",                      # Ballpea
    "둥근 콩 씨앗": "item_corp_bean_seed_1",            # Ballpea Seeds
    "둥근 콩 껍질": "item_byproduct_bean_1",            # Ballpea Pod
    "둥근 콩 껍질 가루": "item_byproduct_bean_moss_1",  # Ballpea Pod Powder
    "청경채": "item_corp_cabbage_1",                    # Cabbage
    "청경채 씨앗": "item_corp_cabbage_seed_1",          # Cabbage Seeds
    "유채꽃": "item_corp_canolaflower_1",               # Oilseed Bloom
    "유채꽃 씨앗": "item_corp_canolaflower_seed_1",     # Oilseeds
    "다미버섯": "item_corp_mushroom_1",                 # Relishroom
    "다미버섯 포자": "item_corp_mushroom_seed_1",       # Relishroom Spores
    "납작 감자": "item_corp_potato_1",                  # Pingtuber
    "납작 감자 덩이줄기": "item_corp_potato_seed_1",    # Pingtuber Cutting
    "납작 감자 잎": "item_byproduct_potato_1",          # Pingtuber Leaf
    "납작 감자 잎 가루": "item_byproduct_potato_moss_1",  # Pingtuber Leaf Powder
    "푸른잎베리": "item_corp_strawberry_1",             # Sourberry
    "푸른잎베리 씨앗": "item_corp_strawberry_seed_1",   # Sourberry Seeds
    "사탕수수": "item_corp_sugarcane_1",                # Crunchcane
    "사탕수수 씨앗": "item_corp_sugarcane_seed_1",      # Crunchcane Cutting
    "토마토": "item_corp_tomato_1",                     # Matoberry
    "토마토 씨앗": "item_corp_tomato_seed_1",           # Matoberry Seeds
    "월과": "item_corp_whitegourd_1",                   # Whitemelon
    "월과 씨앗": "item_corp_whitegourd_seed_1",         # Whitemelon Seeds
    "밀가루": "item_Ingredient_flour_1",                # Flour
    "고춧가루": "item_Ingredient_paprika_1",            # Ground Pepper
    "전분": "item_Ingredient_starch_1",                 # Starch
    "설탕": "item_Ingredient_sugar_1",                  # Sugar
    "유채기름": "item_Ingredient_oil_1",                # Seed Oil
    "포만 사료": "item_ranch_fodder_1",                 # Yummy Feed
    "복합 포만 사료": "item_ranch_fodder_2",            # Double-Yummy Feed
    "우유": "item_ranch_milk_1",                        # Milk
    "고급 우유": "item_ranch_milk_2",                   # Milk [A]
    "병에 담긴 우유": "item_inn_drink_2",               # Bottled Milk
    "병에 담긴 사탕수수 주스": "item_inn_drink_4",      # Bottled Canejuice
    "병에 담긴 고급 우유": "item_inn_drink_7",          # Bottled Milk [A]
    "병에 담긴 노을베리 음료": "item_inn_drink_10",     # Bottled Duskberry Juice
}

# IP 는 기체 반응로의 확률 출력(맑은 50% / 탁한 50%)을 두 레시피로 나눠 둔다. 청사진에는 맑은 쪽을 넣는다.
RECIPE_OVERRIDE = {
    "기체 반응로:기체 형식양+기체 형동>맑은 기체 휘동+탁한 기체 휘동":
        {"ip_recipe": "gas_reactor_gas_copper_bright_clear_1", "ip_machine": "gas_reactor_1",
         "note": "IP 는 맑은/탁한을 별도 레시피로 둠(확률 출력 표현 차이)"},
}

BASES = {"무릉": "wuling_protocol_core", "4번 협곡": "valley4_protocol_core"}


def dump(ip_repo: Path) -> list:
    tmp = ip_repo / "_ef_dump_recipes.ts"
    tmp.write_text(DUMP_TS, encoding="utf-8")
    try:
        out = subprocess.run(["npx", "tsx", "--tsconfig", "tsconfig.app.json", tmp.name],
                             cwd=ip_repo, capture_output=True, text=True, timeout=600)
    finally:
        tmp.unlink(missing_ok=True)
    if out.returncode != 0:
        sys.exit(f"IP 덤프 실패(IP 저장소에서 npm ci 필요):\n{out.stderr[-2000:]}")
    return json.loads(out.stdout)


def git_head(repo: Path | None) -> str | None:
    if not repo:
        return None
    r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=repo, capture_output=True, text=True)
    return r.stdout.strip() or None


def item_map() -> dict:
    md = (ROOT / "docs" / "xcheck_ip_recipes.md").read_text(encoding="utf-8")
    sec = md.split("## 추정 이름 대응", 1)[1]
    return {m.group(1): m.group(2) for m in re.finditer(r"^\| ([^|]+?) \| `([a-z0-9_]+)` \|$", sec, re.M)}


def side(flows, items):
    out = []
    for f in flows:
        if f["item"] not in items:
            return None
        out.append((items[f["item"]], float(f["qty"])))
    return tuple(sorted(out))


def build(ip_recipes: list, commit: str | None) -> tuple[dict, list]:
    items = {**item_map(), **AGRI}
    ours = json.loads((ROOT / "data" / "recipes.json").read_text(encoding="utf-8"))["recipes"]
    idx = {}
    for r in ip_recipes:
        key = (r["machineId"], tuple(sorted((f["itemId"], float(f["amount"])) for f in r.get("inputs", []))),
               tuple(sorted((f["itemId"], float(f["amount"])) for f in r.get("outputs", []))))
        idx.setdefault(key, []).append(r)
    recipes, missing = {}, []
    for r in ours:
        if r["kind"] != "craft":
            continue
        ins, outs = side(r["inputs"], items), side(r["outputs"], items)
        cands = MACHINE_MAP.get(r["machine"], [])
        hit = None
        if ins is not None and outs is not None:
            for m in cands:
                for c in idx.get((m, ins, outs), []):
                    if abs(c["durationSeconds"] - r["time_s"]) < 1e-9:
                        hit = c
                        break
                if hit:
                    break
            if not hit:  # 확률 출력 등 수량 표기가 다른 경우: 설비·품목 종류·시간만으로
                kinds = lambda s: tuple(sorted({i for i, _ in s}))
                for (m, ci, co), cs in idx.items():
                    if m in cands and kinds(ci) == kinds(ins) and kinds(co) == kinds(outs):
                        for c in cs:
                            if abs(c["durationSeconds"] - r["time_s"]) < 1e-9:
                                hit = c
                                break
                    if hit:
                        break
        if r["id"] in RECIPE_OVERRIDE:
            recipes[r["id"]] = RECIPE_OVERRIDE[r["id"]]
        elif hit:
            recipes[r["id"]] = {"ip_recipe": hit["id"], "ip_machine": hit["machineId"]}
        else:
            why = "품목 이름 대응 없음(IP 에 해당 품목 없음)" if ins is None or outs is None else "IP 에 같은 레시피 없음"
            missing.append((r["id"], why))
    doc = {
        "meta": {"source": {"name": "IndustrialPlanner", "ref": commit, "date": str(date.today())},
                 "note": "IP 청사진 출력용 대응표. tools/import_ip_map.py 가 생성. 비공개 개인용(명세 §5)."},
        "bases": BASES,
        "items": dict(sorted(items.items())),
        "recipes": recipes,
    }
    return doc, missing


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ip_repo", nargs="?", type=Path)
    ap.add_argument("--recipes", type=Path, help="미리 덤프한 RECIPE_DEFINITIONS JSON")
    ap.add_argument("--commit", help="--recipes 사용 시 IP 커밋 표기")
    ap.add_argument("--save-dump", type=Path)
    a = ap.parse_args(argv)
    if a.recipes:
        raw, commit = json.loads(a.recipes.read_text(encoding="utf-8")), a.commit
    elif a.ip_repo:
        raw, commit = dump(a.ip_repo), git_head(a.ip_repo)
        if a.save_dump:
            a.save_dump.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
    else:
        ap.error("IP 저장소 경로나 --recipes 가 필요합니다")
    doc, missing = build(raw, commit)
    (ROOT / "data" / "ip_map.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    why = Counter(w for _, w in missing)
    print(f"IP 레시피 {len(raw)} / 대응 {len(doc['recipes'])} / 대응 없음 {len(missing)} {dict(why)} → data/ip_map.json")
    for rid, w in missing:
        print(f"  - {rid}: {w}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
