"""IndustrialPlanner(IP) 설비 정의 → data/machines.json 초안 + docs/machines_report.md.

IP 라이선스: MIT. 이 저장소(비공개, 개인용)에서만 쓴다(명세 §5).

동작
  1) IP 저장소에서 `npx tsx`로 ENTITY_DEFINITIONS 와 en/zh 이름표를 JSON으로 덤프한다
     (덤프용 .ts 파일을 IP의 src/ 에 잠깐 만들었다가 지운다. IP 저장소에 `npm ci` 가 되어 있어야 함).
     또는 --entities 로 미리 덤프한 JSON을 넘긴다.
  2) 크기·전력·포트·범위를 옮기고, 원본 md 설비 이름(한국어)과 대응시킨다.
  3) 원본 md(recipes.json)의 전력과 다르면 보고서에 적는다(어느 쪽도 고치지 않음).

좌표: IP와 같다. 회전 0 기준, 설비 왼쪽 위 칸이 (0,0), x 오른쪽 +, y 아래쪽 +.
포트: pos=[x,y] 는 포트가 붙은 설비 칸, face 는 그 칸에서 포트가 바라보는 변(N/E/S/W).
범위: rects=[{x,y,w,h}] 설비 원점 기준. 전력 기둥(power)과 기체 분산기(gas), 명회로 영역(env).

사용
  python tools/import_industrialplanner.py <IP 저장소 경로>
  python tools/import_industrialplanner.py --entities dump.json
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DOCS = ROOT / "docs"

DUMP_TS = r"""
import { ENTITY_DEFINITIONS } from "@/registry/entity-definition";
import EN from "@/shared/i18n/en-us/registry";
import ZH from "@/shared/i18n/zh-cn/registry";
const strip = (k: string, v: unknown) => (typeof v === "function" ? undefined : v);
process.stdout.write(JSON.stringify({ entities: ENTITY_DEFINITIONS, en: EN, zh: ZH }, strip));
"""

# IP 설비 id → 원본 md 설비 이름(한국어). 한 IP 설비가 md의 여러 이름(지역 변형)에 대응할 수 있다.
# IP 변형(alter-variant: liquid/gas 등)은 포트 구성만 다른 같은 게임 설비다.
KO = {
    "furnance_1": ["정련로"], "furnance_1_liquid": ["정련로(액체)"],
    "grinder_1": ["분쇄기", "분쇄기(무릉)"],
    "cmpt_mc_1": ["부품 가공기", "부품 가공기(무릉)"],
    "shaper_1": ["성형기", "성형기(무릉)"], "shaper_1_gas": ["성형기(무릉)"],
    "seedcol_1": ["씨앗추출기"],
    "planter_1": ["재배기(기본)"], "planter_1_liquid": ["재배기(액체)"],
    "winder_1": ["장비 부품 합성기(4번 협곡)", "장비 부품 합성기(무릉)"],
    "tools_asm_mc_1": ["포장기(4번 협곡)", "포장기(무릉)"],
    "thickener_1": ["연마기"],
    "filling_pd_mc_1": ["충진기(기본)"], "filling_pd_mc_1_liquid": ["충진기(액체)", "충진기(기체)"],
    "mix_pool_1": ["반응기"], "mix_pool_2": ["확장 반응기"],
    "liquid_purifier_1": ["정제기"], "liquid_purifier_1_gas": ["정제기"],
    "xiranite_oven_1": ["천화로"],
    "dismantler_1": ["분해기"],
    "transmuter_1_gastrans": ["액체-기체 전환기"], "transmuter_1_liquidtrans": ["액체-기체 전환기"],
    "transmuter_2_gastrans": ["고체-기체 전환기"], "transmuter_2_solidtrans": ["고체-기체 전환기"],
    "gas_reactor_1": ["기체 반응로"],
    "magic_balancer_1": ["균형로"],
    "magic_spawner_1": ["명회로"], "magic_spawner_2": ["분화 명회로"],
    "liquid_cleaner_1": ["오염수 처리기"],
    "water_purifier_node_1": ["정수 노드"],
    "power_sta_1": ["열에너지 뱅크"],
    "power_diffuser_1": ["전력 기둥"],
    "vaporizer_1": ["기체 분산기"],
    "gas_pump_1": ["기체 수집기"],
    "water_pump_1": ["양수기"],
    "miner_2": ["전동 채굴기"], "miner_3": ["전동 채굴기 II"], "miner_4": ["수력 채굴기"],
    "log_splitter": ["분류기"], "log_converger": ["합류기"], "log_connector": ["물류 브릿지"],
    "log_admission": ["아이템 컨트롤 포트"],
    "pipe_splitter": ["파이프 분류기"], "pipe_converger": ["파이프 합류기"],
    "pipe_connector": ["파이프 물류 브릿지"], "pipe_admission": ["파이프 컨트롤 포트"],
    "belt_straight_1x1": ["컨베이어 벨트"], "pipe_straight_1x1": ["파이프"],
    # 창고·코어(재희 님 확인 2026-12-18 정식 명칭)
    "sp_hub_1": ["프로토콜 코어"], "sp_sub_hub_1": ["서브 코어"], "storager_1": ["프로토콜 저장함"],
    "loader_1": ["창고 입력 포트"], "unloader_1": ["창고 출력 포트"],
    "log_hongs_bus": ["창고 입출력 라인 기초 장치"], "log_hongs_bus_source": ["창고 입출력 핵심 장치"],
}
# 재희 님이 게임에서 확인한 설비(명세 §6). 확인 날짜.
VERIFIED = {mid: "2026-12-18" for mid in (
    "furnance_1", "furnance_1_liquid", "mix_pool_1", "xiranite_oven_1", "magic_spawner_1", "magic_spawner_2",
    "magic_balancer_1", "power_diffuser_1", "sp_hub_1", "sp_sub_hub_1")}
# IP에 없는 설비: 재희 님 확인으로 다른 설비의 크기·포트를 빌려 만든다. 전력은 원본 md 값.
DERIVED = [
    {"id": "water_pump_acid_2", "from": "water_pump_1", "name_ko": ["내산성 양수기 II"],
     "note": "크기·포트는 양수기와 같음(재희 님 게임 확인 2026-12-18), 전력은 원본 md"},
]

# 배치에 쓰지 않는 IP 항목(치트, 농지, 울타리, 시험용, 범위 표시용 가상 설비 등)
SKIP_PREFIX = ("cheat_", "soil_", "wuling_fence_", "magic_spawner_range_", "regional_test", "int_system_")
SKIP_UIGROUP = {"cheat"}

FACE = {"NORTH": "N", "EAST": "E", "SOUTH": "S", "WEST": "W"}
# IP portGroups.kind: 1 = 아이템(벨트), 6 = 유체(파이프)
LANE = {1: "belt", 6: "pipe"}
# §6 게임 확인 요청 대상(명세)
CONFIRM = ["정련로", "정련로(액체)", "반응기", "천화로", "명회로", "분화 명회로", "균형로", "전력 기둥", "내산성 양수기 II"]


def dump(ip_repo: Path) -> dict:
    tmp = ip_repo / "src" / "__endfield_dump.ts"
    tmp.write_text(DUMP_TS, encoding="utf-8")
    try:
        out = subprocess.run(["npx", "tsx", "--tsconfig", "tsconfig.app.json", str(tmp.relative_to(ip_repo))],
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


def rect(r: dict) -> dict:
    lr = r["localRect"]
    return {"x": lr["x"], "y": lr["y"], "w": lr["width"], "h": lr["height"]}


def convert(raw: dict) -> list[dict]:
    en, zh = raw.get("en", {}), raw.get("zh", {})
    out = []
    for e in raw["entities"]:
        eid = e["id"]
        if eid.startswith(SKIP_PREFIX) or e.get("uiGroup") in SKIP_UIGROUP:
            continue
        ports = []
        for g in e.get("portGroups") or []:
            lane = LANE.get(g.get("kind"), "pipe" if g.get("isPipe") else "belt")
            for p in g["ports"]:
                ports.append({"pos": [p["localCellX"], p["localCellY"]], "face": FACE[p["edge"]],
                              "dir": g["direction"], "lane": lane, "group": g["id"]})
        ranges = []
        for r in e.get("ranges") or []:
            kind = r.get("interactionKind") or ("env" if (r.get("placementRule") or {}).get("groupId") ==
                                                 "stacked-environment-transformation" else r.get("visualId"))
            item = {"id": r["id"], "kind": kind, "rects": [rect(r)], "coverage": r.get("coverage")}
            pr = r.get("placementRule")
            if pr:
                item["overlap"] = pr.get("overlap")
                item["allowed_segments"] = pr.get("allowedSegments")
            ranges.append(item)
        tags = e.get("tags") or []
        variant_of = next((t.split(":", 1)[1] for t in tags if t.startswith("alter:")), None)
        variant = next((t.split(":", 1)[1] for t in tags if t.startswith("alter-variant:")), None)
        nk = e.get("nameKey", "")
        out.append({
            "id": eid,
            "name_ko": KO.get(eid, []),
            "name_en": en.get(nk), "name_zh": zh.get(nk),
            "w": e["footprint"]["width"], "h": e["footprint"]["height"],
            "power": e.get("powerDemand", 0) or 0,
            "requires_power": bool(e.get("requiresPower")),
            "ui_group": e.get("uiGroup"),
            "variant_of": variant_of, "variant": variant,
            "ports": ports,
            "ranges": ranges,
            "region_tags": [t for t in tags if t in ("武陵", "OuterRingAllowed", "InnerRingNotAllowed")],
            "verified": {"in_game": eid in VERIFIED, "date": VERIFIED.get(eid)},
        })
    return out


def add_derived(machines: list[dict]) -> None:
    by_id = {m["id"]: m for m in machines}
    pw = md_power()
    for d in DERIVED:
        base = json.loads(json.dumps(by_id[d["from"]]))
        base.update(id=d["id"], name_ko=d["name_ko"], name_en=None, name_zh=None, variant_of=None, variant=None,
                    derived_from=d["from"], note=d["note"], verified={"in_game": True, "date": "2026-12-18"})
        p = sorted(pw.get(d["name_ko"][0], set()))
        if p:
            base["power"] = p[0]
        machines.append(base)


def md_power() -> dict:
    rec = json.loads((DATA / "recipes.json").read_text(encoding="utf-8"))["recipes"]
    pw: dict = {}
    for r in rec:
        if r.get("derived") or r.get("power") is None:
            continue
        pw.setdefault(r["machine"], set()).add(r["power"])
    return pw


def report(machines: list[dict], commit: str | None) -> str:
    pw = md_power()
    by_ko: dict = {}
    for m in machines:
        for k in m["name_ko"]:
            by_ko.setdefault(k, []).append(m)
    L = ["# IndustrialPlanner 설비 가져오기 보고 (import_industrialplanner.py)", "",
         f"IP 커밋: `{commit or '알 수 없음'}` / 설비 {len(machines)}개 (치트·농지·울타리·시험용 제외)", "",
         "## 원본 md 설비 ↔ IP 대응", "",
         "| 원본 md 설비 | IP id | 크기 | IP 전력 | md 전력 | 포트(입/출) | 범위 |", "| --- | --- | --- | --- | --- | --- | --- |"]
    diffs = []
    for ko in sorted(set(pw) | set(by_ko)):
        ms = by_ko.get(ko, [])
        mdp = sorted(pw.get(ko, set()))
        mdp_s = ", ".join(f"{v:g}" for v in mdp) or "-"
        if not ms:
            L.append(f"| {ko} | (대응 없음) | - | - | {mdp_s} | - | - |")
            continue
        for m in ms:
            nin = sum(p["dir"] == "input" for p in m["ports"])
            nout = sum(p["dir"] == "output" for p in m["ports"])
            rng = ", ".join(f"{r['kind']} {r['rects'][0]}" for r in m["ranges"]) or "-"
            L.append(f"| {ko} | `{m['id']}` | {m['w']}×{m['h']} | {m['power']:g} | {mdp_s} | {nin}/{nout} | {rng} |")
            if mdp and any(abs(v - m["power"]) > 1e-9 for v in mdp):
                diffs.append(f"- {ko}: md {mdp_s} / IP `{m['id']}` {m['power']:g}")
    L += ["", "## 전력 차이(원본 md ↔ IP)", ""] + (diffs or ["- 없음"])
    unmapped = [m["id"] for m in machines if not m["name_ko"]]
    L += ["", "## 원본 md에 없는 IP 설비(이름 대응 없음)", "", ", ".join(f"`{u}`" for u in unmapped) or "없음"]
    L += ["", "## 명세 §6 게임 확인 요청(크기·포트·범위)", "",
          "| 설비 | IP 크기 | 포트(회전 0, [x,y] 면 방향 종류) | 범위 | 게임 확인 |", "| --- | --- | --- | --- | --- |"]
    for ko in CONFIRM:
        for m in by_ko.get(ko, []):
            ps = "<br>".join(f"{p['dir'][:2] == 'in' and '입' or '출'} {p['pos']} {p['face']} {p['lane']}" for p in m["ports"])
            rng = "<br>".join(f"{r['kind']} x={r['rects'][0]['x']} y={r['rects'][0]['y']} "
                              f"{r['rects'][0]['w']}×{r['rects'][0]['h']}" for r in m["ranges"]) or "-"
            ok = m["verified"]["date"] if m["verified"]["in_game"] else "미확인"
            L.append(f"| {ko} (`{m['id']}`) | {m['w']}×{m['h']} | {ps or '-'} | {rng} | {ok} |")
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ip_repo", nargs="?", type=Path, help="IndustrialPlanner 저장소 경로")
    ap.add_argument("--entities", type=Path, help="미리 덤프한 JSON({entities, en, zh})")
    ap.add_argument("--save-dump", type=Path, help="덤프 JSON 저장 경로(IP 커밋도 함께 저장)")
    ap.add_argument("--commit", help="--entities 사용 시 IP 커밋 표기")
    a = ap.parse_args(argv)
    if a.entities:
        raw = json.loads(a.entities.read_text(encoding="utf-8"))
    elif a.ip_repo:
        raw = dump(a.ip_repo)
        raw["commit"] = git_head(a.ip_repo)
        if a.save_dump:
            a.save_dump.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
    else:
        ap.error("IP 저장소 경로 또는 --entities 가 필요합니다")
    commit = a.commit or raw.get("commit")
    machines = convert(raw)
    add_derived(machines)
    doc = {"schema": 1, "source": {"name": "IndustrialPlanner", "license": "MIT (비공개 저장소 개인용)",
                                   "commit": commit},
           "coords": "회전 0, 왼쪽 위 (0,0), x 오른쪽 +, y 아래 +. 회전은 시계 방향 90° 단위",
           "machines": machines}
    (DATA / "machines.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (DOCS / "machines_report.md").write_text(report(machines, commit), encoding="utf-8")
    print(f"설비 {len(machines)}개 → data/machines.json, docs/machines_report.md")


if __name__ == "__main__":
    main()
