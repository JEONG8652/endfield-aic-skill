"""layout.json → IndustrialPlanner(IP) 청사진 JSON (BlueprintDocument schemaVersion 7).

IP 에서 '파일에서 청사진 가져오기'로 열 수 있는 형식을 만든다(IP 커밋 46b04917 기준).
  - 설비·전력 기둥: entity {definitionId, position(회전 후 왼쪽 위), rotation, config}
  - 레시피: config.channelRecipes.default = IP 레시피 id (data/ip_map.json)
  - 벨트·파이프: 칸마다 1×1 엔티티(직선 / 시계 방향 회전 / 반시계 방향 회전). 브릿지 칸은 브릿지만 둔다.

먼저 validate 로 배치를 검사한다. 오류가 있으면 내보내지 않는다(--force 로 강제).
좌표·회전 규칙은 IP 와 같다(회전 0 왼쪽 위 (0,0), y 아래로 증가, 시계 방향 회전).
"""
from __future__ import annotations

import argparse
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from . import data as D
from .validate import BRIDGES, DIRS, FACES, OPP, validate_layout

SCHEMA_VERSION = 7
HEADING_ROT = {"E": 0, "S": 90, "W": 180, "N": 270}  # 직선 벨트(입력 서쪽 → 출력 동쪽)가 회전 0
TILES = {"belt": ("belt_straight_1x1", "belt_turn_cw_1x1", "belt_turn_ccw_1x1"),
         "pipe": ("pipe_straight_1x1", "pipe_turn_cw_1x1", "pipe_turn_ccw_1x1")}


CHEAT = {"solid": "cheat_infinite_solid", "liquid": "cheat_infinite_liquid", "gas": "cheat_infinite_gas"}


class ExportError(Exception):
    pass


def load_ip_map(data_dir: Path | None = None) -> dict:
    d = Path(data_dir) if data_dir else D.DATA_DIR
    return json.loads((d / "ip_map.json").read_text(encoding="utf-8"))


def _heading(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    for f, (x, y) in DIRS.items():
        if (x, y) == (dx, dy):
            return f
    raise ExportError(f"벨트 경로가 이어지지 않습니다: {a} → {b}")


def _tile(lane, h_in, h_out):
    straight, cw, ccw = TILES[lane]
    i = FACES.index(h_in)
    if h_out == h_in:
        return straight, HEADING_ROT[h_in]
    if h_out == FACES[(i + 1) % 4]:   # 오른쪽으로 꺾임. 회전 0: 서쪽으로 들어와 북쪽으로 나감
        return cw, (HEADING_ROT[h_in] - 180) % 360
    if h_out == FACES[(i - 1) % 4]:   # 왼쪽으로 꺾임. 회전 0: 남쪽으로 들어와 동쪽으로 나감
        return ccw, (HEADING_ROT[h_in] - 90) % 360
    raise ExportError(f"벨트가 제자리에서 되돌아갑니다({h_in} → {h_out})")


def line_tiles(ln: dict, bridge_cells: set) -> list[tuple]:
    """벨트·파이프 한 줄 → [(칸, 타일 id, 회전)]. 들어오는/나가는 방향은 포트 면에서 정한다."""
    path = [tuple(c) for c in ln["path"]]
    src, dst = ln.get("src"), ln.get("dst")
    hs = [_heading(path[i], path[i + 1]) for i in range(len(path) - 1)]
    if isinstance(src, tuple):
        first = src[0].ports[src[1]]["face"]          # 출력 포트 면 방향으로 나와서 들어온다
    else:
        first = hs[0] if hs else None
    if isinstance(dst, tuple):
        last = OPP[dst[0].ports[dst[1]]["face"]]       # 입력 포트 쪽으로 나간다
    else:
        last = hs[-1] if hs else first
    if first is None:
        first = last
    if first is None:
        raise ExportError(f"{ln['id']}: 한 칸짜리 줄의 방향을 정할 수 없습니다(포트에 닿지 않음)")
    ins = [first] + hs
    outs = hs + [last]
    out = []
    for c, a, b in zip(path, ins, outs):
        if c in bridge_cells:
            continue
        tid, rot = _tile(ln["lane"], a, b)
        out.append((c, tid, rot))
    return out


def _domain(lane, item_id):
    if lane == "belt":
        return "solid"
    return "gas" if (item_id or "").startswith("item_gas") else "liquid"


# 레시피 채널 이름이 "default" 가 아닌 설비(IP 46b04917 의 EntityDefinition.recipeChannels 로 확인).
# 반응기는 ch1~ch4(확장 ch1~ch8) 중 하나에 레시피를 넣는다. 그 밖의 해당 설비(정수 노드, 소각기 등)는 배치 범위 밖.
RECIPE_CHANNEL = {"mix_pool_1": "ch1", "mix_pool_2": "ch1"}


def to_blueprint(layout: dict, data_dir: Path | None = None, base: str | None = None,
                 name: str | None = None, force: bool = False,
                 fixtures: bool = False) -> tuple[dict, list[str]]:
    """fixtures=True: 외부 공급/반출 줄 끝에 IP 시험용 무한 공급원·소각기(cheat_infinite_*)를 붙인다.
    IP 시뮬레이션으로 흐름을 확인하는 용도이며, 실제 게임 배치에는 쓰지 않는다."""
    res = validate_layout(layout, data_dir)
    if not res["ok"] and not force:
        msgs = "; ".join(f"[{e['code']}] {e['msg']}" for e in res["errors"][:5])
        raise ExportError(f"검증 오류 {len(res['errors'])}건 — 내보내지 않습니다: {msgs}")
    v = res["_validator"]
    ipmap = load_ip_map(data_dir)
    notes: list[str] = []
    region = layout.get("region", "")
    base_id = base or ipmap["bases"].get(region)
    if not base_id:
        raise ExportError(f"지역 '{region}'의 IP 거점 id 가 없습니다. --base 로 지정하세요")

    entities, order = {}, []

    def add(eid, def_id, x, y, rot, config=None):
        entities[eid] = {"id": eid, "definitionId": def_id, "position": {"x": x, "y": y},
                         "rotation": rot, "config": config or {}, "tags": []}
        order.append(eid)

    bridge_cells = set()
    for uid, p in v.placed.items():
        def_id = p.m.get("derived_from") or p.m["id"]
        if def_id != p.m["id"]:
            notes.append(f"{uid}: {p.m['id']}는 IP 에 없어 {def_id}(크기·포트 같음)로 내보냄")
        config = {}
        rid = p.spec.get("recipe")
        if rid:
            hit = ipmap["recipes"].get(rid)
            if hit:
                config = {"channelRecipes": {RECIPE_CHANNEL.get(def_id, "default"): hit["ip_recipe"]}}
                if hit["ip_machine"] != def_id:
                    notes.append(f"{uid}: 레시피의 IP 설비는 {hit['ip_machine']}, 배치 설비는 {def_id}")
                if hit.get("note"):
                    notes.append(f"{uid}: {hit['note']}")
            else:
                notes.append(f"{uid}: 레시피 '{rid}'에 대응하는 IP 레시피가 없어 레시피 없이 내보냄")
        if p.m["id"] in BRIDGES:
            bridge_cells |= p.cells
        if fixtures and def_id.startswith("planter_") and p.recipes:
            # 씨앗 순환(재배기 ↔ 씨앗추출기)은 처음 씨앗이 없으면 시작하지 않는다(게임에서도 손으로 넣어 줌).
            # 시험용으로 재배기 입력 칸(storageSlotGroups[0] = item_input_buffer)에 씨앗 50개를 넣어 둔다.
            seed = next((ipmap["items"].get(i["item"]) for i in p.recipes[0].get("inputs") or []
                         if ipmap["items"].get(i["item"], "").startswith("item_") and
                         not ipmap["items"].get(i["item"], "").startswith(("item_liquid", "item_gas"))), None)
            if seed:
                config = {**config, "storageSlotGroups[0].slots[0].initialItemType": seed,
                          "storageSlotGroups[0].slots[0].initialCount": 50}
                notes.append(f"{uid}: 시험용으로 씨앗 {seed} 50개를 미리 넣음(씨앗 순환 시동)")
        add(uid, def_id, p.x, p.y, p.rot, config)

    for li, ln in enumerate(v.lines, 1):   # 칸 id: line<줄 번호>-<칸 번호> (줄 번호는 layout 의 belts → pipes 순서)
        if not ln["path"]:
            continue
        for k, ((x, y), tid, rot) in enumerate(line_tiles(ln, bridge_cells), 1):
            add(f"line{li}-{k}", tid, x, y, rot)

    # 반응기 출력 포트는 내보낼 품목을 포트마다 정해 줘야 한다(IP acceptRule, 기본은 빈 규칙이라 아무것도 안 나감).
    # portGroups 번호 = machines.json 의 포트 group 이 처음 나오는 순서(IP 정의 순서와 같음: item_output, item_input,
    # fluid_output_a, fluid_output_b, fluid_input), ports 번호 = 같은 group 안에서의 순서.
    for ln in v.lines:
        src = ln.get("src")
        if not (isinstance(src, tuple) and (src[0].m.get("derived_from") or src[0].m["id"]) in RECIPE_CHANNEL):
            continue
        p, k = src
        port = p.m["ports"][k]
        groups = list(dict.fromkeys(q.get("group") for q in p.m["ports"]))
        pi = sum(1 for q in p.m["ports"][:k] if q.get("group") == port.get("group"))
        item_id = ipmap["items"].get(ln.get("item") or "")
        if item_id and port.get("group"):
            entities[p.uid]["config"][f"portGroups[{groups.index(port['group'])}].ports[{pi}].acceptRule"] = {
                "base": {"kind": "item", "itemId": item_id}, "exclude": []}

    if fixtures:
        for ln in v.lines:
            if not ln["path"]:
                continue
            item_id = ipmap["items"].get(ln.get("item") or "")
            dom = _domain(ln["lane"], item_id)
            path = [tuple(c) for c in ln["path"]]
            if ln.get("src") == "external":
                h = _heading(path[0], path[1]) if len(path) > 1 else OPP[ln["dst"][0].ports[ln["dst"][1]]["face"]]
                dx, dy = DIRS[h]
                cfg = {}
                if item_id:
                    pre = "storageSlotGroups[1].slots[0]"   # infinite_output_buffer
                    cfg = {f"{pre}.lock": item_id, f"{pre}.initialItemType": item_id, f"{pre}.initialCount": 0,
                           f"{pre}.ignoreStock": False,
                           "cheatSource.itemsPerMinute": int(round(float(ln["spec"].get("rate") or 0))) or None}
                    cfg = {k: val for k, val in cfg.items() if val is not None}
                else:
                    notes.append(f"{ln['id']}: 품목 '{ln.get('item')}'의 IP id 가 없어 공급원에 품목을 지정하지 못함")
                add(f"test-source-{ln['id']}", CHEAT[dom], path[0][0] - dx, path[0][1] - dy, 0, cfg)
            if ln.get("dst") == "external":
                h = _heading(path[-2], path[-1]) if len(path) > 1 else ln["src"][0].ports[ln["src"][1]]["face"]
                dx, dy = DIRS[h]
                add(f"test-sink-{ln['id']}", CHEAT[dom], path[-1][0] + dx, path[-1][1] + dy, 0)

    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    doc = {
        "schemaVersion": SCHEMA_VERSION,
        "blueprintId": str(uuid.uuid4()),
        "version": "",
        "name": (name or layout.get("name") or "endfield-factory")[:120],
        "description": "endfield-factory 배치에서 내보냄",
        "baseId": base_id,
        "initialGridPoint": {"x": 0, "y": 0},
        "entities": entities,
        "entityOrder": order,
        "slotLinks": [],
        "regions": [],
        "createdAt": now,
        "updatedAt": now,
    }
    ext = [ln["id"] for ln in v.lines if ln.get("src") == "external" or ln.get("dst") == "external"]
    if ext and not fixtures:
        notes.append(f"외부 공급/반출 줄({', '.join(ext)})은 끝이 비어 있습니다. IP 에서 창고 반입/반출구를 이어 주세요")
    return doc, notes


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="efcli export-ip", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("layout", type=Path)
    ap.add_argument("-o", "--out", type=Path, help="출력 경로(기본: <layout>.ip.json)")
    ap.add_argument("--base", help="IP 거점 id(기본: 지역별 기본값)")
    ap.add_argument("--name")
    ap.add_argument("--force", action="store_true", help="검증 오류가 있어도 내보내기")
    ap.add_argument("--test-fixtures", action="store_true",
                    help="외부 공급/반출 끝에 IP 시험용 무한 공급원·소각기를 붙임(IP 시뮬레이션 확인용)")
    a = ap.parse_args(argv)
    layout = json.loads(a.layout.read_text(encoding="utf-8"))
    try:
        doc, notes = to_blueprint(layout, base=a.base, name=a.name, force=a.force, fixtures=a.test_fixtures)
    except ExportError as e:
        print(f"내보내기 실패: {e}", file=sys.stderr)
        return 1
    out = a.out or a.layout.with_suffix(".ip.json")
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    n_route = sum(1 for e in doc["entities"].values() if e["definitionId"].endswith("_1x1"))
    print(f"IP 청사진 → {out} (엔티티 {len(doc['entities'])}개, 벨트·파이프 칸 {n_route}개, 거점 {doc['baseId']})")
    for s in notes:
        print(f"  - {s}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
