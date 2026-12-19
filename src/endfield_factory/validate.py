"""배치 검증기: layout.json 을 설비·레시피·지역 규칙으로 검사한다.

검사 항목(명세 §3-4)
  1. 격자: 영역 밖, 막힌 칸, 설비·전력 기둥·벨트·파이프 칸 겹침(교차는 물류 브릿지에서만)
  2. 연결: 포트 종류(벨트/파이프)·방향(입/출), 끊긴 벨트(이웃하지 않은 칸), 끝점이 포트에 닿지 않음,
           레시피 품목과 벨트 품목 불일치, 미연결 필수 출력(출력이 막히면 설비가 멈춤), 미연결 입력
  3. 처리량: 벨트 30 / 파이프 120 PPM, 분류기(균등 분배)·합류기(합산)·컨트롤 포트(통과 속도)·브릿지(교차)
  4. 전력: 전력 기둥 범위 안에 전력 소비 설비가 걸쳐 있는지, 총 소비 ≤ 발전(기본 + 열에너지 뱅크 + 지정 공급)
  5. 환경: 명회로 영역 완전 중첩(부분 중첩 금지)·최대 4층·명/회/형 판정·형은 명=회(1+1, 2+2),
           식양 기체 6 PPM 이상 공급, 영역을 지나는 벨트의 변환율, 안정/산성 환경 겹침 금지,
           환경 전용 레시피 설비가 해당 환경 범위 안에 완전히 들어가는지, 기체 분산기 6 PPM 이상
  6. 지역: 채굴기·수집기·양수기 채취량 ≤ 지역 상한, 설비 대수 상한(천화로 16, 정수 노드 1),
           무릉 전용 설비(IP 태그 武陵)를 다른 지역에 둔 경우

좌표: 왼쪽 위 (0,0), x 오른쪽 +, y 아래 +. rot 는 시계 방향 0/90/180/270.
포트 바깥 칸 = 포트가 붙은 설비 칸 + 포트가 바라보는 방향. 출력 포트에 이어지는 벨트는 그 칸에서 시작하고,
입력 포트에 이어지는 벨트는 그 칸에서 끝난다.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path

from . import data as D

BELT_PPM, PIPE_PPM = 30.0, 120.0
DIRS = {"N": (0, -1), "E": (1, 0), "S": (0, 1), "W": (-1, 0)}
FACES = ["N", "E", "S", "W"]
OPP = {"N": "S", "S": "N", "E": "W", "W": "E"}
BASE_POWER = 200.0
BANK_BURN_S = 40.0
ENV_MIN_GAS = 6.0
ENV_P = {1: 0.2, 2: 0.4, 3: 0.6, 4: 1.0}
HENG_P = {1: 0.4, 2: 0.8}
ENV_CONVERT = {  # 원본 md 명회로 규칙
    "ming": {"식양": "명형 식양", "적동 조각": "명형 적동"},
    "hui": {"식양": "회형 식양", "적동 조각": "회형 적동"},
    "heng": {"식양": "형식양", "적동 조각": "형동"},
}
REGION_TAG = {"무릉": "武陵"}
SPLITTERS = {"log_splitter", "pipe_splitter"}
CONVERGERS = {"log_converger", "pipe_converger"}
BRIDGES = {"log_connector", "pipe_connector"}
# 파이프가 위로 지나갈 수 있는 벨트 물류 설비(분배기·합류기·브릿지·컨트롤 포트): 벨트 칸 전부 됨
PIPE_OVER = {"log_splitter", "log_converger", "log_connector", "log_admission"}
ADMISSIONS = {"log_admission", "pipe_admission"}
# 벨트는 거점 부지 밖(테두리 포함)으로 절대 못 나가고, 벨트용 설비도 부지 안에만.
# 파이프는 테두리까지 나갈 수 있다.
# 기체 수집 지점 1곳의 PPM(docs/05_muleung_gas_veins.md: 고농도 20, 저농도 = 50%)
GAS_HIGH_PPM, GAS_LOW_PPM = 20.0, 10.0


def gas_supply(f: float, high: int, low: int):
    """f PPM 이상을 내도록 고농도·저농도 지점을 모을 때 가장 작은 합. 모자라면 None."""
    best = None
    for a in range(high + 1):
        b = max(0, math.ceil((f - GAS_HIGH_PPM * a) / GAS_LOW_PPM - 1e-9))
        if b <= low:
            v = GAS_HIGH_PPM * a + GAS_LOW_PPM * b
            best = v if best is None else min(best, v)
    return best


BELT_INNER_ONLY = {"log_splitter", "log_converger", "log_connector", "log_admission"}
# 파이프 컨트롤 포트는 다리가 없어 그 밑으로 벨트가 지날 수 있다
BELT_UNDER = {"pipe_admission"}
LOGISTIC_NODES = SPLITTERS | CONVERGERS | ADMISSIONS
SPAWNERS = {"magic_spawner_1", "magic_spawner_2"}
VAPORIZER = "vaporizer_1"
POLE = "power_diffuser_1"
BANK = "power_sta_1"
PURIFIER_NODE = "water_purifier_node_1"
DISPERSER_GAS = {"비활성 기체": "stable", "산성 기체": "acid"}
ENV_KO = {"stable": "안정", "acid": "산성", "ming": "명", "hui": "회", "heng": "형"}
MAX_COUNT = {"천화로": 16}
MAX_COUNT_ID: dict = {}
# 정수 노드: 무릉성 바깥에 고정된 시설. 부지 공간을 차지하지 않고 암관 입출구로 잇는다.
# layout 에는 노드를 놓지 않고, 암관 입구/출구에 "link": "정수 노드"를 적는다.
CONDUIT_IN = {"udpipe_loader_1", "udpipe_loader_2"}
CONDUIT_OUT = {"udpipe_unloader_1", "udpipe_unloader_2"}
NODE_LINK = "정수 노드"
# 자연채취: 기체 수집기 등으로 모은 자원은 바깥에서 암관으로 들여온다. 바깥 입구는 놓지 않고
# 거점 안 암관 출구만 둔다(link 없음 또는 "자연채취"). 거점 안에서 서로 잇는 암관만 입구·출구 짝이 필요하다.
NATURAL_LINK = "자연채취"
NODE_IN_ITEM, NODE_OUT_ITEM, NODE_RATIO = "오염수", "양정 폐액", 30.0
# 아래 상한은 노드의 포트 수(입력 3, 출력 1, 파이프 120)에서 옮긴 제안값(미확인)
# 게임 구성(다중 암관 입구 1 = 포트 2, 암관 입구 1 = 포트 1, 암관 출구 1 = 포트 1)과 같음
NODE_MAX_IN_PORTS, NODE_MAX_OUT_PORTS, NODE_MAX_IN_PPM = 3, 1, 360.0
NODE_BASE = "wuling_protocol_core"   # 정수 노드는 무릉성에서만 잇는다
# 거점 테두리에 놓을 수 있는 설비: machines.json region_tags 의 OuterRingAllowed(IP 표시).
# 게임 확인: 양수기·암관·기체 수집기·오염수 처리기·저장 탱크·분류기·합류기·파이프 컨트롤 포트.
# 암관도 테두리에 놓을 수 있으나 점수 50. 양수기·기체 수집기는 부지 안 금지(INNER_BAN_TAG)
RING_TAG = "OuterRingAllowed"
# 부지 안에 놓을 수 없는 설비(IP region_tags). 양수기·산성 양수기·기체 수집기·정수 노드.
# 게임에서도 부지 안에 놓을 수 없음
INNER_BAN_TAG = "InnerRingNotAllowed"
# 창고·코어. 같은 지역(무릉 / 4번 협곡)의 모든 거점이 창고 하나를 공유한다.
CORE_MAIN, CORE_SUB = "sp_hub_1", "sp_sub_hub_1"     # 프로토콜 코어 / 서브 코어(9×9, 거점마다 1개, 뺄 수 없음)
CORES = {CORE_MAIN, CORE_SUB}
STASH = "storager_1"          # 프로토콜 저장함: 전력이 연결되면 받은 것을 창고로 원격 전송(창고에서 받지는 못함)
WH_IN, WH_OUT = "loader_1", "unloader_1"            # 창고 입력 포트(창고로 넣음) / 창고 출력 포트(창고에서 꺼냄)
BUS_SEG, BUS_SRC = "log_hongs_bus", "log_hongs_bus_source"   # 창고 입출력 라인 기초 장치 / 핵심 장치
WAREHOUSE_DEVICES = CORES | {STASH, WH_IN, WH_OUT, BUS_SEG, BUS_SRC}
# 파이프는 창고 포트·라인 장치 위를 지날 수 있다(IP allowPipeOverlap)
PIPE_OVER |= {WH_IN, WH_OUT, BUS_SEG, BUS_SRC}


# ---------------------------------------------------------------------------
# 데이터
# ---------------------------------------------------------------------------

def load_machines(data_dir: Path | None = None) -> dict:
    d = Path(data_dir) if data_dir else D.DATA_DIR
    doc = json.loads((d / "machines.json").read_text(encoding="utf-8"))
    return {m["id"]: m for m in doc["machines"]}


@dataclass
class Issue:
    level: str          # "error" | "warn"
    code: str
    msg: str
    where: str = ""
    cells: list = field(default_factory=list)   # 문제 칸 [(x, y)]
    hint: str = ""                               # 고치는 방법(배치안을 고치는 AI·사람용)

    def text(self):
        tag = "오류" if self.level == "error" else "경고"
        t = f"[{tag}] {self.code}: {self.msg}" + (f" ({self.where})" if self.where else "")
        return t + (f"\n      → {self.hint}" if self.hint else "")


@dataclass
class Placed:
    uid: str
    m: dict
    x: int
    y: int
    rot: int
    spec: dict
    w: int = 0
    h: int = 0
    cells: set = field(default_factory=set)
    ports: list = field(default_factory=list)   # [{cell, face, out_cell, dir, lane, group}]
    ranges: list = field(default_factory=list)  # [{id, kind, rect(x,y,w,h), coverage}]


# ---------------------------------------------------------------------------
# 기하
# ---------------------------------------------------------------------------

def rot_point(x, y, w, h, rot):
    """회전 0 기준 지역 좌표 → 회전 후 지역 좌표(시계 방향)."""
    r = rot % 360
    if r == 0:
        return x, y
    if r == 90:
        return h - 1 - y, x
    if r == 180:
        return w - 1 - x, h - 1 - y
    if r == 270:
        return y, w - 1 - x
    raise ValueError(f"rot 는 0/90/180/270: {rot}")


def rot_face(face, rot):
    return FACES[(FACES.index(face) + (rot % 360) // 90) % 4]


def rot_rect(r, w, h, rot):
    x1, y1 = rot_point(r["x"], r["y"], w, h, rot)
    x2, y2 = rot_point(r["x"] + r["w"] - 1, r["y"] + r["h"] - 1, w, h, rot)
    return (min(x1, x2), min(y1, y2), abs(x2 - x1) + 1, abs(y2 - y1) + 1)


def rect_cells(r):
    x, y, w, h = r
    return {(i, j) for i in range(x, x + w) for j in range(y, y + h)}


UPKEEP_GROUP = "consume_input"   # 상시 소모(upkeep)를 받는 포트 묶음(IP 정의 이름). 예: 전환기의 식양 기체 6 PPM


def upkeep_key(item: str) -> str:
    """상시 소모 입력은 같은 품목의 일반 입력·출력과 따로 센다(전용 포트로만 받음)."""
    return f"유지:{item}"


def has_upkeep_port(m: dict) -> bool:
    return any(p.get("group") == UPKEEP_GROUP for p in m["ports"])


def place(uid, m, spec) -> Placed:
    rot = int(spec.get("rot", 0))
    x0, y0 = int(spec["x"]), int(spec["y"])
    w, h = (m["h"], m["w"]) if rot % 180 else (m["w"], m["h"])
    p = Placed(uid, m, x0, y0, rot, spec, w, h)
    p.cells = {(x0 + i, y0 + j) for i in range(w) for j in range(h)}
    for port in m["ports"]:
        lx, ly = rot_point(port["pos"][0], port["pos"][1], m["w"], m["h"], rot)
        face = rot_face(port["face"], rot)
        cx, cy = x0 + lx, y0 + ly
        dx, dy = DIRS[face]
        p.ports.append({"cell": (cx, cy), "face": face, "out_cell": (cx + dx, cy + dy), "dir": port["dir"],
                        "lane": port["lane"], "group": port.get("group")})
    for r in m.get("ranges", []):
        for rr in r["rects"]:
            rx, ry, rw, rh = rot_rect(rr, m["w"], m["h"], rot)
            p.ranges.append({"id": r["id"], "kind": r["kind"], "rect": (x0 + rx, y0 + ry, rw, rh),
                             "coverage": r.get("coverage")})
    return p


def fmt(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


# ---------------------------------------------------------------------------
# 검증
# ---------------------------------------------------------------------------

class Validator:
    def __init__(self, layout: dict, machines: dict, recipes: list, regions: dict, bases: list | None = None):
        self.L = layout
        self.bases = bases if bases is not None else D.load_bases()
        self.base = None            # data/bases.json 의 거점(layout 의 "base")
        self.warehouse = set()      # 4번 협곡 창고 입출력 라인이 차지한 테두리 칸
        self.machines = machines
        self.recipes = {r["id"]: r for r in recipes}
        self.recipe_list = recipes
        self.regions = regions
        self.region = layout.get("region", "")
        self.issues: list[Issue] = []
        self.placed: dict[str, Placed] = {}
        self.lines: list[dict] = []      # 벨트·파이프
        self.report: dict = {}

    # -- 공통 ------------------------------------------------------------
    def err(self, code, msg, where="", cells=(), hint=""):
        self.issues.append(Issue("error", code, msg, where, [list(c) for c in cells], hint))

    def warn(self, code, msg, where="", cells=(), hint=""):
        self.issues.append(Issue("warn", code, msg, where, [list(c) for c in cells], hint))

    def run(self) -> dict:
        self._place()
        self._grid()
        self._warehouse_geom()
        self._recipes()
        self._connect()
        self._flows()
        self._power()
        self._environments()
        self._region()
        self._score()
        from . import feedback as FB    # 고칠 곳 목록·층 비교
        self.report["score"]["tiers"] = FB.tiers(self.report["score"])
        self.report["feedback"] = FB.build(self)
        errors = [i for i in self.issues if i.level == "error"]
        return {"ok": not errors, "errors": [i.__dict__ for i in errors],
                "warnings": [i.__dict__ for i in self.issues if i.level == "warn"],
                "score": self.report.get("score"), "report": self.report}

    # -- 1. 배치 ------------------------------------------------------------
    def _place(self):
        seen = set()
        for spec in self.L.get("machines", []):
            uid = str(spec.get("uid") or f"{spec.get('id')}@{spec.get('x')},{spec.get('y')}")
            if uid in seen:
                self.err("uid 중복", f"설비 uid '{uid}'가 두 번 쓰였습니다")
                continue
            seen.add(uid)
            m = self.machines.get(spec.get("id"))
            if not m:
                self.err("설비 없음", f"machines.json 에 없는 설비 id '{spec.get('id')}'", uid)
                continue
            try:
                self.placed[uid] = place(uid, m, spec)
            except (ValueError, KeyError) as e:
                self.err("배치 값 오류", str(e), uid)
        for k, pole in enumerate(self.L.get("poles", [])):
            spec = {"id": POLE, "x": pole["x"], "y": pole["y"], "rot": 0}
            self.placed[f"pole{k + 1}"] = place(f"pole{k + 1}", self.machines[POLE], spec)

    def _resolve_base(self):
        """layout 의 "base"(거점 id 또는 한국어·중국어 이름) → data/bases.json 항목."""
        key = self.L.get("base")
        if not key:
            return None
        for b in self.bases:
            if key in (b["id"], b.get("name_ko"), b.get("site_zh"), b.get("zone_zh"), *b.get("aliases", [])):
                if self.region and b["region"] != self.region:
                    self.err("거점 지역", f"거점 '{key}'는 {b['region']} 거점인데 region 이 '{self.region}'입니다")
                return b
        ids = ", ".join(b["id"] for b in self.bases if not self.region or b["region"] == self.region)
        self.err("거점 없음", f"data/bases.json 에 없는 거점 '{key}'", hint=f"쓸 수 있는 거점: {ids}")
        return None

    def _grid(self):
        area = self.L.get("area", {})
        W, H = area.get("w"), area.get("h")
        blocked = set()
        for b in area.get("blocked", []):
            blocked |= rect_cells((b["x"], b["y"], b.get("w", 1), b.get("h", 1)))
        # 거점: 부지 크기(최대 확장) + 경계 밖 테두리. 설비는 부지(area) 안, 벨트·파이프는 테두리까지
        base = self.base = self._resolve_base()
        ring = 0
        if base:
            bw, bh, ring = base["size"]["w"], base["size"]["h"], base["outer_ring"]
            if W is None or H is None:
                W, H = bw, bh
            elif W > bw or H > bh:
                self.err("부지 초과", f"area {W}×{H}가 거점 {base['id']} 부지 {bw}×{bh}보다 큽니다", "area",
                         hint=f"area 를 {bw}×{bh} 이하로 줄이고 설비를 그 안으로 모으세요")
            wl = base.get("warehouse_line") or {}
            if wl.get("placement") == "ring":
                for r in wl.get("cells", []):
                    self.warehouse |= rect_cells((r["x"], r["y"], r["w"], r["h"]))
                blocked |= self.warehouse
            self.line_bounds = (-ring, -ring, bw + ring, bh + ring)
        else:
            self.line_bounds = None if W is None else (0, 0, W, H)
        self.ring = ring
        self.area_wh = (W, H)
        self.blocked = blocked
        occ: dict = {}
        lb = self.line_bounds
        self.straddle = []
        for p in self.placed.values():
            # 테두리용 설비는 부득이할 때만 테두리에(점수 감점: 설비 30, 암관 50)
            # 정수 노드에 잇는 암관은 부지 안에만
            in_ring_ok = bool(ring and RING_TAG in (p.m.get("region_tags") or [])
                              and p.m["id"] not in BELT_INNER_ONLY
                              and not (p.m["id"] in CONDUIT_IN | CONDUIT_OUT and p.spec.get("link") == NODE_LINK))
            if ring and W is not None and INNER_BAN_TAG in (p.m.get("region_tags") or []):
                inner = sorted(c for c in p.cells if 0 <= c[0] < W and 0 <= c[1] < H)
                if inner:
                    self.err("부지 안 금지", f"{self._name(p)}는 부지 안에 놓을 수 없습니다(칸 {inner[0]} 등 {len(inner)}칸이 부지 안)",
                             p.uid, inner, f"설비 전체를 경계 밖 테두리({ring}칸)로 옮기세요. 거점 안으로는 암관이나 파이프로 들여옵니다")
            if in_ring_ok and W is not None:
                inside = sum(1 for c in p.cells if 0 <= c[0] < W and 0 <= c[1] < H)
                if 0 < inside < len(p.cells):
                    # 부지와 테두리에 걸친 배치는 웬만하면 피한다. 금지는 아니고 경고 + 점수 감점
                    self.straddle.append(p.uid)
                    self.warn("부지 경계 걸침", f"{self._name(p)}가 부지 안과 테두리에 걸쳐 있습니다({self._rect(p)})", p.uid,
                              sorted(p.cells), "웬만하면 부지 안이나 테두리 한쪽에 다 들어가게 옮기세요")
            for c in p.cells:
                if in_ring_ok and lb[0] <= c[0] < lb[2] and lb[1] <= c[1] < lb[3]:
                    continue
                if W is not None and not (0 <= c[0] < W and 0 <= c[1] < H):
                    self.err("영역 밖", f"{self._name(p)} 칸 {c}가 영역({W}×{H}) 밖입니다", p.uid, [c],
                             "설비를 영역 안으로 옮기거나 area 를 넓히세요"
                             + (f"(경계 밖 테두리 {ring}칸에는 벨트·파이프와 테두리용 설비(양수기·기체 수집기·암관·오염수 처리기·"
                                f"저장 탱크·파이프 분류기·파이프 합류기·파이프 컨트롤 포트)만 놓을 수 있습니다. 벨트용 설비와 정수 노드에 잇는 암관은 부지 안)"
                                if ring else ""))
                    break
            for c in p.cells & blocked:
                what = "창고 입출력 라인 칸" if c in self.warehouse else "막힌 칸"
                self.err("막힌 칸", f"{self._name(p)}가 {what} {c}에 놓였습니다", p.uid, [c])
                break
            for c in p.cells:
                if c in occ:
                    self.err("겹침", f"{self._name(p)}와 {self._name(occ[c])}가 칸 {c}에서 겹칩니다", p.uid, [c],
                             f"{self._name(p)}의 차지 칸 {self._rect(p)}과 {self._name(occ[c])}의 {self._rect(occ[c])}이 겹치지 않게 옮기세요")
                    break
                occ[c] = p
        self.occ = occ
        # 벨트·파이프 칸
        lane_occ: dict = {}
        for kind in ("belts", "pipes"):
            for k, ln in enumerate(self.L.get(kind, [])):
                lane = "belt" if kind == "belts" else "pipe"
                lid = ln.get("id") or f"{'벨트' if lane == 'belt' else '파이프'}{k + 1}"
                path = [tuple(c) for c in ln.get("path", [])]
                line = {"id": lid, "lane": lane, "item": ln.get("item"), "path": path, "spec": ln}
                self.lines.append(line)
                if not path:
                    self.err("빈 경로", f"{lid}에 path 가 없습니다", lid)
                    continue
                for a, b in zip(path, path[1:]):
                    if abs(a[0] - b[0]) + abs(a[1] - b[1]) != 1:
                        self.err("끊긴 벨트", f"{lid}의 {a} → {b}가 이웃 칸이 아닙니다", lid, [a, b],
                                 "path 는 상하좌우로 한 칸씩 이어진 칸 목록이어야 합니다(efcli route 로 경로를 받을 수 있음)")
                if len(set(path)) != len(path):
                    self.err("경로 중복 칸", f"{lid}가 같은 칸을 두 번 지납니다", lid)
                lb = self.line_bounds
                for c in path:
                    if lane == "belt" and base and not (0 <= c[0] < base["size"]["w"] and 0 <= c[1] < base["size"]["h"]):
                        self.err("벨트 부지 밖", f"{lid} 칸 {c}가 부지({base['size']['w']}×{base['size']['h']}) 밖입니다. "
                                 "벨트는 테두리로도 나갈 수 없습니다", lid, [c],
                                 "벨트는 부지 안으로만 돌리세요(파이프는 테두리까지 갈 수 있음)")
                        break
                    if lb is not None and not (lb[0] <= c[0] < lb[2] and lb[1] <= c[1] < lb[3]):
                        self.err("영역 밖", f"{lid} 칸 {c}가 영역 밖입니다"
                                 + (f"(거점 부지 + 테두리 {ring}칸: x {lb[0]}..{lb[2] - 1}, y {lb[1]}..{lb[3] - 1})" if base else ""),
                                 lid, [c])
                        break
                    if c in blocked:
                        what = "창고 입출력 라인 칸" if c in self.warehouse else "막힌 칸"
                        self.err("막힌 칸", f"{lid}가 {what} {c}를 지납니다", lid, [c],
                                 "창고 입출력 라인은 테두리에 깔려 있어 지날 수 없습니다. 부지 첫 줄에서 시작/끝내세요"
                                 if c in self.warehouse else "")
                        break
                    holder = occ.get(c)
                    if holder and lane == "pipe" and holder.m["id"] in PIPE_OVER:
                        holder = None  # 파이프는 벨트 물류 설비 위를 지날 수 있다
                    if holder and lane == "belt" and holder.m["id"] in BELT_UNDER:
                        holder = None  # 벨트는 파이프 컨트롤 포트 밑을 지날 수 있다
                    if holder and holder.m["id"] not in BRIDGES:
                        extra = (" (파이프 분류기·합류기는 다리가 있어 벨트와도 겹칠 수 없음)"
                                 if holder.m["id"] in {"pipe_splitter", "pipe_converger"} else "")
                        self.err("겹침", f"{lid}가 {self._name(holder)}의 칸 {c}를 지납니다{extra}", lid, [c],
                                 f"{self._name(holder)}(차지 칸 {self._rect(holder)})를 돌아가게 경로를 바꾸세요")
                        break
                    if holder and holder.m["id"] in BRIDGES and holder.m["ports"][0]["lane"] != lane:
                        self.err("브릿지 종류", f"{lid}({lane})가 {self._name(holder)}를 지납니다", lid)
                    lane_occ.setdefault(c, []).append((line, path.index(c)))
        for c, all_users in lane_occ.items():
            # 벨트와 파이프는 같은 칸에 겹칠 수 있다. 같은 종류끼리만 교차 규칙을 본다.
            for lane in ("belt", "pipe"):
                users = [u for u in all_users if u[0]["lane"] == lane]
                if len(users) >= 2:
                    self._check_cross(c, users, occ)
        self.lane_occ = lane_occ

    def _check_cross(self, c, users, occ):
        holder = occ.get(c)
        names = ", ".join(u[0]["id"] for u in users)
        if not holder or holder.m["id"] not in BRIDGES:
            self.err("교차", f"칸 {c}: {names} 겹침. 같은 종류끼리의 교차는 물류 브릿지에서만 가능합니다", names, [c],
                     "같은 종류(벨트끼리·파이프끼리)가 직각으로 곧게 지나면 그 칸에 브릿지(log_connector / pipe_connector)를 "
                     "두고, 아니면 한 줄을 돌아가게 하세요. 벨트와 파이프는 서로 겹쳐 지나도 됩니다")
            return
        if len(users) > 2:
            self.err("교차", f"브릿지 칸 {c}에 3개 이상이 지납니다: {names}", names, [c])
            return
        dirs = []
        for line, i in users:
            p = line["path"]
            nb = p[i - 1] if i > 0 else p[i + 1] if i + 1 < len(p) else None
            dirs.append("x" if nb and nb[1] == c[1] else "y")
        if dirs[0] == dirs[1]:
            self.err("교차", f"브릿지 칸 {c}: {names} 직각 교차가 아닙니다", names, [c])

    # -- 레시피 ------------------------------------------------------------
    def _recipes(self):
        tag = REGION_TAG.get(self.region)
        counts: dict = {}
        for p in self.placed.values():
            m = p.m
            if "武陵" in m.get("region_tags", []) and tag != "武陵":
                self.err("지역 설비", f"{self._name(p)}는 무릉 전용입니다(현재 지역: {self.region})", p.uid)
            ids = p.spec.get("recipe")
            ids = [ids] if isinstance(ids, str) else (ids or [])
            p.recipes = []
            for rid in ids:
                r = self.recipes.get(rid)
                if not r:
                    self.err("레시피 없음", f"recipes.json 에 없는 레시피 '{rid}'", p.uid)
                    continue
                if r["machine"] not in m["name_ko"]:
                    self.err("레시피-설비 불일치", f"'{rid}'는 {r['machine']} 레시피인데 설비는 {self._name(p)}입니다", p.uid)
                    continue
                if r.get("region") not in (self.region, None) and not (self.region == "무릉" and r["region"] == "4번 협곡"):
                    self.err("레시피 지역", f"'{rid}'는 {r['region']} 레시피입니다", p.uid)
                p.recipes.append(r)
            slots = [r["rules"]["slots"]["capacity"] for r in p.recipes if (r.get("rules") or {}).get("slots")]
            if len(p.recipes) > 1:
                if not slots:
                    self.err("레시피 여러 개", f"{self._name(p)}는 슬롯 설비가 아니라 레시피를 하나만 쓸 수 있습니다", p.uid)
                else:
                    uniq = {io["item"] for r in p.recipes for io in r["inputs"] + r["outputs"]}
                    if len(uniq) > min(slots):
                        self.err("슬롯 초과", f"{self._name(p)}: 고유 재료 {len(uniq)}종 > 슬롯 {min(slots)}", p.uid)
            for r in p.recipes:
                counts[r["machine"]] = counts.get(r["machine"], 0) + 1
            counts["#" + m["id"]] = counts.get("#" + m["id"], 0) + 1
            if m["id"] not in LOGISTIC_NODES | BRIDGES | SPAWNERS | CONDUIT_IN | CONDUIT_OUT | WAREHOUSE_DEVICES \
                    | {VAPORIZER, POLE, BANK, PURIFIER_NODE} \
                    and m["ports"] and not p.recipes and not p.spec.get("idle"):
                self.warn("레시피 미지정", f"{self._name(p)}에 recipe 가 없습니다(흐름 계산에서 제외)", p.uid)
        self._node_conduits()
        for name, mx in MAX_COUNT.items():
            if counts.get(name, 0) > mx:
                self.err("대수 상한", f"{name} {counts[name]}대 > 상한 {mx}대")
        for mid, mx in MAX_COUNT_ID.items():
            if counts.get("#" + mid, 0) > mx:
                self.err("대수 상한", f"{self.machines[mid]['name_ko'][0]} {counts['#' + mid]}대 > 상한 {mx}대")

    def _node_conduits(self):
        """정수 노드는 부지 밖 고정 시설: 노드를 직접 놓으면 오류, 암관 입구/출구에 link 로 잇는다."""
        self.node_in = [p for p in self.placed.values() if p.m["id"] in CONDUIT_IN and p.spec.get("link") == NODE_LINK]
        self.node_out = [p for p in self.placed.values() if p.m["id"] in CONDUIT_OUT and p.spec.get("link") == NODE_LINK]
        for p in self.placed.values():
            if p.m["id"] == PURIFIER_NODE:
                self.err("정수 노드 배치", f"{self._name(p)}: 정수 노드는 무릉성 바깥에 고정된 시설이라 부지에 놓지 않습니다", p.uid, [],
                         "노드를 지우고, 암관 입구(udpipe_loader_1/2)에 오염수를, 암관 출구(udpipe_unloader_1/2)에서 양정 폐액을 "
                         "잇고 둘 다 \"link\": \"정수 노드\"를 적으세요")
        # 거점 안 암관 짝: 같은 link 값의 입구 → 출구(정수 노드 외). 유체 1종, 처리량 = min(입구 포트, 출구 포트) × 120
        self.channels: dict = {}
        self.natural_out = []
        for p in self.placed.values():
            if p.m["id"] in CONDUIT_IN | CONDUIT_OUT:
                key = p.spec.get("link")
                if p.m["id"] in CONDUIT_OUT and key in (None, NATURAL_LINK):
                    self.natural_out.append(p)    # 자연채취 자원이 바깥에서 들어오는 출구(짝 없음)
                elif key is None:
                    self.err("암관 짝 없음", f"{self._name(p)}에 link 가 없습니다", p.uid, [],
                             "거점 안에서 잇는 암관이면 입구와 출구에 같은 \"link\" 값(예: \"청정수1\")을, 정수 노드면 \"정수 노드\"를 "
                             "적으세요. 자연채취 자원은 바깥 입구 없이 암관 출구만 둡니다")
                elif key != NODE_LINK:
                    ch = self.channels.setdefault(key, {"in": [], "out": []})
                    ch["in" if p.m["id"] in CONDUIT_IN else "out"].append(p)
        for key, ch in self.channels.items():
            if not ch["in"] or not ch["out"]:
                self.err("암관 짝 없음", f"암관 link '{key}'에 {'입구' if not ch['in'] else '출구'}가 없습니다",
                         (ch["in"] or ch["out"])[0].uid)
        if not (self.node_in or self.node_out):
            return
        if self.region and self.region != "무릉":
            self.err("정수 노드 지역", f"정수 노드는 무릉 시설인데 region 이 '{self.region}'입니다")
        base = getattr(self, "base", None)
        if base and base["id"] != NODE_BASE:
            self.err("정수 노드 거점", f"정수 노드는 무릉성({NODE_BASE})에서만 잇습니다. 지금 거점: {base['id']}")
        n_in = sum(len(p.ports) for p in self.node_in)
        n_out = sum(len(p.ports) for p in self.node_out)
        if n_in > NODE_MAX_IN_PORTS:
            self.err("정수 노드 포트", f"정수 노드로 가는 암관 입구 포트 {n_in}개 > 노드 입력 포트 {NODE_MAX_IN_PORTS}개")
        if n_out > NODE_MAX_OUT_PORTS:
            self.err("정수 노드 포트", f"정수 노드에서 오는 암관 출구 포트 {n_out}개 > 노드 출력 포트 {NODE_MAX_OUT_PORTS}개")

    def _node_in_flow(self, flow) -> float:
        return sum(flow[x["id"]] for p in self.node_in for x in self.by_dst.get(p.uid, []) if x["item"] == NODE_IN_ITEM)

    # -- 2. 연결 ------------------------------------------------------------
    def _connect(self):
        out_at: dict = {}
        in_at: dict = {}
        for p in self.placed.values():
            for k, port in enumerate(p.ports):
                (out_at if port["dir"] == "output" else in_at).setdefault(port["out_cell"], []).append((p, k))
        self.port_used = set()
        for ln in self.lines:
            if not ln["path"]:
                continue
            ln["src"] = ln["dst"] = None
            spec = ln["spec"]
            start, end = ln["path"][0], ln["path"][-1]
            ln["src"] = self._match(ln, start, out_at, "output", spec.get("from"))
            ln["dst"] = self._match(ln, end, in_at, "input", spec.get("to"))
            for end_cell, which in ((start, "src"), (end, "dst")):
                if ln[which] != "external":
                    continue
                if self.base and ln["lane"] == "belt":
                    what = "공급" if which == "src" else "반출"
                    self.err("창고 포트 없음", f"{ln['id']}: 거점 배치에서는 벨트를 외부(external)로 {what}할 수 없습니다", ln["id"], [end_cell],
                             "창고에서 꺼낼 때는 창고 출력 포트(unloader_1)나 코어 출력 포트에서 시작하고, 창고로 넣을 때는 "
                             "창고 입력 포트(loader_1)·코어 입력 포트·프로토콜 저장함(storager_1)에서 끝내세요. "
                             "창고 포트는 창고 입출력 라인(4번 협곡은 테두리에 기본 설치, 무릉은 기초·핵심 장치를 직접 설치)에 붙여야 합니다")
                else:
                    self._check_warehouse_end(ln, end_cell, which)

    def _check_warehouse_end(self, ln, cell, which):
        """4번 협곡: 외부 공급·반출은 테두리의 창고 입출력 라인에서만. 무릉은 라인을 부지 안 어디든 놓으므로 제한 없음."""
        b = self.base
        wl = (b or {}).get("warehouse_line") or {}
        if wl.get("placement") != "ring":
            return
        faces = wl.get("faces", [])
        ok = ("N" in faces and cell[1] == 0 and (cell[0], -1) in self.warehouse) or \
             ("W" in faces and cell[0] == 0 and (-1, cell[1]) in self.warehouse)
        if not ok:
            side = "·".join({"N": "북쪽(y=0)", "W": "서쪽(x=0)"}[f] for f in faces)
            what = "공급" if which == "src" else "반출"
            self.err("창고 라인 밖", f"{ln['id']}의 외부 {what} 끝 {cell}가 창고 입출력 라인에 닿지 않습니다", ln["id"], [cell],
                     f"{b['region']} 거점은 창고 입출력 라인이 테두리 {side}에만 있습니다. 그 경계 첫 줄 칸에서 "
                     f"{'시작' if which == 'src' else '끝'}하세요(route 의 edge 가 자동으로 맞춥니다)")

    def _match(self, ln, cell, table, want, ext):
        if ext == "external":
            return "external"
        cands = [(p, k) for p, k in table.get(cell, []) if p.ports[k]["lane"] == ln["lane"]]
        wrong_lane = [(p, k) for p, k in table.get(cell, []) if p.ports[k]["lane"] != ln["lane"]]
        if not cands:
            what = "출력" if want == "output" else "입력"
            if wrong_lane:
                p, k = wrong_lane[0]
                self.err("포트 종류", f"{ln['id']} 끝 {cell}가 {self._name(p)}의 {p.ports[k]['lane']} 포트에 닿습니다", ln["id"])
            else:
                other = self._opposite_port(cell, want)
                hint = f" (방향 반대: {other})" if other else ""
                self.err("끝점 미연결", f"{ln['id']}의 {'시작' if want == 'output' else '끝'} 칸 {cell}: {what} 포트에 닿지 않습니다"
                         f"{hint}. 외부 공급/반출이면 \"{'from' if want == 'output' else 'to'}\": \"external\"", ln["id"],
                         [cell], self._near_port_hint(cell, want, ln["lane"], ln.get("item")))
            return None
        for p, k in cands:
            if (p.uid, k) not in self.port_used:
                self.port_used.add((p.uid, k))
                return (p, k)
        p, k = cands[0]
        self.err("포트 중복 연결", f"{self._name(p)}의 포트 {p.ports[k]['cell']}{p.ports[k]['face']}에 두 줄 이상이 연결됨", ln["id"])
        return None

    def _rect(self, p):
        return f"x {p.x}~{p.x + p.w - 1}, y {p.y}~{p.y + p.h - 1}"

    def _near_port_hint(self, cell, want, lane, item=None):
        """가장 가까운 같은 종류·방향 포트의 '바깥 칸'(줄의 시작/끝이 놓여야 할 칸).
        그 품목을 쓰는(입력) / 내는(출력) 설비의 빈 포트를 먼저 고른다."""
        cands = []
        for p in self.placed.values():
            ios = {io["item"] for r in p.recipes for io in (r["inputs"] if want == "input" else r["outputs"])}
            for k, port in enumerate(p.ports):
                if port["dir"] == want and port["lane"] == lane:
                    oc = port["out_cell"]
                    rank = (0 if item and item in ios else 1) + (0 if (p.uid, k) not in self.port_used else 2)
                    cands.append((rank, abs(oc[0] - cell[0]) + abs(oc[1] - cell[1]), p, port))
        if not cands:
            return ""
        cands.sort(key=lambda t: (t[0], t[1]))
        _, d, p, port = cands[0]
        side = "시작" if want == "output" else "끝"
        head = {"N": "북", "S": "남", "E": "동", "W": "서"}[port["face"] if want == "output" else OPP[port["face"]]]
        return (f"가장 가까운 {('출력' if want == 'output' else '입력')} 포트: {self._name(p)}의 {port['cell']} {port['face']}면 → "
                f"줄의 {side} 칸을 {port['out_cell']}로({d}칸 차이), 그 칸에서 {head}쪽으로 "
                f"{'나가야' if want == 'output' else '들어와야'} 합니다")

    def _free_ports(self, p, lane, want):
        used = {k for (u, k) in self.port_used if u == p.uid}
        return [port["out_cell"] for k, port in enumerate(p.ports)
                if k not in used and port["lane"] == lane and port["dir"] == want]

    def _opposite_port(self, cell, want):
        for p in self.placed.values():
            for port in p.ports:
                if port["out_cell"] == cell and port["dir"] != want:
                    return f"{self._name(p)}의 {'입력' if port['dir'] == 'input' else '출력'} 포트"
        return None

    # -- 창고·코어 ------------------------------------------------------------
    @staticmethod
    def _edge_touch(a, b):
        """두 설비의 사각형이 변으로 맞닿는가(겹치지 않고 한 변을 일부라도 공유)."""
        ax2, ay2, bx2, by2 = a.x + a.w, a.y + a.h, b.x + b.w, b.y + b.h
        ov_x = a.x < bx2 and b.x < ax2
        ov_y = a.y < by2 and b.y < ay2
        return (ov_x and (ay2 == b.y or by2 == a.y)) or (ov_y and (ax2 == b.x or bx2 == a.x))

    def _warehouse_geom(self):
        """코어(거점마다 1개, 뺄 수 없음)·창고 입출력 라인·창고 포트 부착 검사."""
        base = self.base
        cores = [p for p in self.placed.values() if p.m["id"] in CORES]
        if base and base.get("core"):
            want = base["core"]
            wname = self.machines[want]["name_ko"][0]
            if not cores:
                self.err("코어 없음", f"거점 {base.get('name_ko') or base['id']}에는 {wname}(9×9)가 있습니다. 코어는 뺄 수 없습니다", "", [],
                         f"machines 에 {{\"uid\": \"코어\", \"id\": \"{want}\", \"x\": .., \"y\": ..}}를 넣고, 그 9×9 칸을 피해 배치하세요")
            for p in cores:
                if p.m["id"] != want:
                    self.err("코어 종류", f"{self._name(p)}: 이 거점의 코어는 {wname}({want})입니다", p.uid)
            if len(cores) > 1:
                self.err("코어 개수", f"코어가 {len(cores)}개입니다. 거점마다 1개입니다", cores[1].uid)
        # 창고 입출력 라인 칸: 4번 협곡은 테두리에 기본 설치(self.warehouse), 무릉은 직접 놓은 장치
        srcs = [p for p in self.placed.values() if p.m["id"] == BUS_SRC]
        segs = [p for p in self.placed.values() if p.m["id"] == BUS_SEG]
        wl = (base or {}).get("warehouse_line") or {}
        if base and wl.get("placement") == "ring" and (srcs or segs):
            self.err("창고 라인 기본 설치", "4번 협곡 거점은 창고 입출력 라인이 테두리에 기본으로 깔려 있어 기초·핵심 장치를 놓지 않습니다",
                     (srcs + segs)[0].uid)
        valid = set()
        changed = True
        while changed:
            changed = False
            for q in segs:
                if q.uid not in valid and any(self._edge_touch(q, o) for o in srcs + [x for x in segs if x.uid in valid]):
                    valid.add(q.uid)
                    changed = True
        for q in segs:
            if q.uid not in valid:
                self.err("창고 라인 끊김", f"{self._name(q)}가 창고 입출력 핵심 장치에 이어져 있지 않습니다", q.uid, [],
                         "기초 장치(4×8)는 핵심 장치(4×4)나 핵심 장치에 이어진 기초 장치에 변으로 맞닿게 두세요")
        for mid, key in ((BUS_SEG, "max_sections"), (BUS_SRC, "max_cores")):
            n = len(segs if mid == BUS_SEG else srcs)
            if wl.get(key) is not None and n > wl[key]:
                self.err("대수 상한", f"{self.machines[mid]['name_ko'][0]} {n}개 > 이 거점 상한 {wl[key]}개")
        bus = set(self.warehouse) if wl.get("placement") == "ring" else set()
        for q in srcs + [x for x in segs if x.uid in valid]:
            bus |= q.cells
        self.bus_cells = bus
        # 창고 포트: 포트 반대쪽 변이 라인에 맞닿아야 한다
        check = bool(base) or bool(srcs or segs)
        for p in self.placed.values():
            if p.m["id"] not in (WH_IN, WH_OUT) or not check:
                continue
            face = p.ports[0]["face"]
            back = OPP[face]
            dx, dy = DIRS[back]
            edge = [c for c in p.cells if (c[0] + dx, c[1] + dy) not in p.cells]
            if not any((c[0] + dx, c[1] + dy) in bus for c in edge):
                self.err("창고 포트 미부착", f"{self._name(p)}의 {({'N': '북', 'S': '남', 'E': '동', 'W': '서'})[back]}쪽 변이 창고 입출력 라인에 닿지 않습니다",
                         p.uid, sorted(p.cells),
                         "창고 포트는 포트 반대쪽 변을 창고 입출력 라인(4번 협곡: 테두리 라인, 무릉: 핵심 장치나 이어진 기초 장치)에 붙이세요. "
                         "4번 협곡 북쪽 라인이면 y = 0 에 rot 0 으로 둡니다")

    def _warehouse_flow(self, lines, flow):
        """창고로 들어가는 양 / 창고에서 나오는 양. 최종 생산품은 창고로 들어가야 한다."""
        wh_in, wh_out = {}, {}
        stash_items: dict = {}
        for ln in lines:
            f = flow.get(ln["id"], 0.0)
            src, dst = ln.get("src"), ln.get("dst")
            if dst == "external" or (isinstance(dst, tuple) and (dst[0].m["id"] in CORES | {WH_IN}
                                                               or (dst[0].m["id"] == STASH and not self.by_src.get(dst[0].uid)))):
                wh_in[ln["item"]] = wh_in.get(ln["item"], 0.0) + f
            if isinstance(dst, tuple) and dst[0].m["id"] == STASH:
                stash_items.setdefault(dst[0].uid, set()).add(ln["item"])
            if src == "external" or (isinstance(src, tuple) and src[0].m["id"] in CORES | {WH_OUT}):
                wh_out[ln["item"]] = wh_out.get(ln["item"], 0.0) + f
        for uid, items in stash_items.items():
            if len(items) > 1:
                self.warn("저장함 품목 여러 개", f"{self._name(self.placed[uid])}에 {len(items)}종({', '.join(sorted(items))})이 들어갑니다", uid, [],
                          "한 품목이 가득 차면 저장함 전체가 막혀 다른 품목 라인도 멈춥니다. 생산품 1종마다 저장함 1개를 두세요")
        self.report["warehouse"] = {"in_ppm": {k: round(v, 4) for k, v in sorted(wh_in.items())},
                                    "out_ppm": {k: round(v, 4) for k, v in sorted(wh_out.items())}}
        if self.base:
            for it, v in (self.L.get("targets") or {}).items():
                if float(v) > 0 and wh_in.get(it, 0.0) <= 1e-9:
                    self.err("창고 미반입", f"최종 생산품 '{it}'이 창고로 들어가지 않습니다", it, [],
                             "최종 생산품 줄을 창고 입력 포트(loader_1)·코어 입력 포트·프로토콜 저장함(storager_1)으로 끝내세요")

    # -- 3. 흐름·처리량 ------------------------------------------------------
    def _net(self, p) -> dict:
        """설비 1대가 전속력일 때 아이템별 순 PPM(+출력, −입력). 같은 설비 안에서 도는 중간재는 상쇄."""
        net: dict = {}
        for r in p.recipes:
            t = r.get("time_s") or 0
            if t <= 0:
                continue
            for io in r["inputs"]:
                net[io["item"]] = net.get(io["item"], 0) - io["qty"] * 60 / t
            for io in r["outputs"]:
                net[io["item"]] = net.get(io["item"], 0) + io["qty"] * 60 / t * io.get("prob", 1.0)
            for u in (r.get("rules") or {}).get("upkeep", []) or []:
                key = upkeep_key(u["item"]) if has_upkeep_port(p.m) else u["item"]
                net[key] = net.get(key, 0) - u["ppm"]
        if p.m["id"] == BANK and p.spec.get("item"):
            net[p.spec["item"]] = -60 / BANK_BURN_S
        return {k: v for k, v in net.items() if abs(v) > 1e-9}

    def _flows(self):
        self._zone_conversions()
        lines = [ln for ln in self.lines if ln.get("path")]
        by_src: dict = {}
        by_dst: dict = {}
        for ln in lines:
            if isinstance(ln.get("src"), tuple):
                by_src.setdefault(ln["src"][0].uid, []).append(ln)
            if isinstance(ln.get("dst"), tuple):
                by_dst.setdefault(ln["dst"][0].uid, []).append(ln)
        self.by_src, self.by_dst = by_src, by_dst
        # 정수 노드 암관: 입구는 오염수만, 출구는 양정 폐액만. 출구가 막히면 노드가 멈춘다
        for p in getattr(self, "node_in", []):
            for ln in by_dst.get(p.uid, []):
                if ln["item"] != NODE_IN_ITEM:
                    self.err("품목 불일치", f"{ln['id']}({ln['item']}): 정수 노드 암관 입구는 {NODE_IN_ITEM}만 받습니다", ln["id"])
        for p in getattr(self, "node_out", []):
            for ln in by_src.get(p.uid, []):
                if ln["item"] != NODE_OUT_ITEM:
                    self.err("품목 불일치", f"{ln['id']}({ln['item']}): 정수 노드 암관 출구는 {NODE_OUT_ITEM}만 냅니다", ln["id"])
        if getattr(self, "node_in", None) and not any(by_src.get(p.uid) for p in self.node_out):
            self.err("미연결 출력", f"정수 노드의 {NODE_OUT_ITEM}: 받는 암관 출구(link 정수 노드)와 줄이 없습니다. 출력이 막히면 노드가 멈춥니다")
        for key, ch in getattr(self, "channels", {}).items():
            items = {ln["item"] for p in ch["in"] for ln in by_dst.get(p.uid, [])}
            if len(items) > 1:
                self.err("암관 품목", f"암관 link '{key}'에 여러 유체가 들어갑니다({', '.join(sorted(items))}). 암관 한 쌍은 1종만", key)
            for p in ch["out"]:
                for ln in by_src.get(p.uid, []):
                    if items and ln["item"] not in items:
                        self.err("품목 불일치", f"{ln['id']}({ln['item']}): 암관 link '{key}'로 오는 것은 {', '.join(sorted(items))}입니다", ln["id"])
        nat = self._natural_items()
        for p in getattr(self, "natural_out", []):
            for ln in by_src.get(p.uid, []):
                if ln["item"] not in nat:
                    self.err("자연채취 품목 아님", f"{ln['id']}({ln['item']}): 짝 없는 암관 출구는 자연채취 자원만 들여옵니다"
                             f"({', '.join(sorted(nat)) or '없음'})", ln["id"], [],
                             "다른 유체면 거점 안 암관 입구와 같은 link 로 짝을 지으세요")
                elif "rate" not in ln["spec"]:
                    self.warn("자연채취 양", f"{ln['id']}({ln['item']}): rate 가 없어 파이프 최대 {fmt(PIPE_PPM)} PPM으로 계산합니다",
                              ln["id"], [], "들여오는 양을 줄에 \"rate\": PPM 으로 적으세요(지역 채취 상한에 들어감)")
        if self.base:
            for ln in lines:
                if ln["lane"] == "pipe" and ln.get("src") == "external" and ln["item"] in nat:
                    self.warn("자연채취는 암관으로", f"{ln['id']}({ln['item']}): 거점 배치에서 자연채취 자원은 부지 안 암관 출구로 들여옵니다",
                              ln["id"], [], "부지 안에 암관 출구(udpipe_unloader_1, link 없음)를 두고 그 출력 포트에서 줄을 시작하세요")
        # 레시피 품목 ↔ 연결 품목
        for p in self.placed.values():
            net = self._net(p)
            if not p.recipes and p.m["id"] not in (BANK,):
                continue
            outs = {k for k, v in net.items() if v > 0}
            ins = {k for k, v in net.items() if v < 0}
            got_out = {}
            for ln in by_src.get(p.uid, []):
                if ln["item"] not in outs:
                    self.err("품목 불일치", f"{ln['id']}({ln['item']}): {self._name(p)}의 출력이 아닙니다(출력: {', '.join(sorted(outs)) or '없음'})", ln["id"])
                got_out[ln["item"]] = got_out.get(ln["item"], 0) + 1
            for it in outs:
                if it not in got_out and not (p.m["id"] in self._auto_out_ids()):
                    lane = "belt" if D.phase(it) == "solid" else "pipe"
                    free = self._free_ports(p, lane, "output")
                    self.err("미연결 출력", f"{self._name(p)}의 출력 '{it}': 받는 벨트/파이프가 없습니다. 출력이 막히면 설비가 멈춥니다", p.uid,
                             free, f"빈 {('벨트' if lane == 'belt' else '파이프')} 출력 포트 바깥 칸 {free}에서 시작하는 줄을 두세요"
                             f"(다른 설비로 가거나 \"to\": \"external\")")
            got_in = {}
            for ln in by_dst.get(p.uid, []):
                it = self._arrive_item(ln)
                if it not in ins and ln["item"] not in ins:
                    self.err("품목 불일치", f"{ln['id']}({it}): {self._name(p)}의 입력이 아닙니다(입력: {', '.join(sorted(ins)) or '없음'})", ln["id"])
                got_in[it] = got_in.get(it, 0) + 1
            for it in ins:
                if it not in got_in:
                    base = it[len(upkeep_key("")):] if it.startswith(upkeep_key("")) else it
                    lane = "belt" if D.phase(base) == "solid" else "pipe"
                    free = [port["out_cell"] for k, port in enumerate(p.ports)
                            if (p.uid, k) not in self.port_used and port["lane"] == lane and port["dir"] == "input"
                            and (port.get("group") == UPKEEP_GROUP) == (base != it)]
                    self.err("미연결 입력", f"{self._name(p)}의 입력 '{it}': 연결된 벨트/파이프가 없습니다", p.uid,
                             free, f"'{base}' 줄의 끝 칸을 빈 입력 포트 바깥 칸 {free} 중 하나로"
                             + (" (상시 소모 전용 포트)" if base != it else ""))
        self._propagate(lines)

    def _absorbed(self, ln, cap):
        """용량을 넘는 공급이 받는 설비의 소비로 다 흡수되는가(넘는 몫은 역압으로 멈춤).
        받는 설비가 그 품목을 받는 줄들의 용량 합 안에서 다 쓸 수 있으면 True.
        외부 공급 줄(지정한 공급량 자체가 용량을 넘음)과 외부 반출 줄은 False."""
        dst = ln.get("dst")
        if not isinstance(dst, tuple) or not isinstance(ln.get("src"), tuple):
            return False
        p = dst[0]
        it = self._arrive_item(ln)
        need = -self._net(p).get(it, 0.0)
        if need <= 0:
            return False
        into = sum(cap[o["id"]] * self._conv_rate(o, it) for o in self.by_dst.get(p.uid, [])
                   if self._arrive_item(o) == it)
        return need <= into + 1e-6

    def _auto_out_ids(self):
        # 채굴기: 지역창고로 자동 이송(포트 없음)
        return {mid for mid, m in self.machines.items() if not m["ports"]}

    def _arrive_item(self, ln):
        conv = ln.get("converted")
        it = conv["to"] if conv and conv["rate"] > 0 else ln["item"]
        dst = ln.get("dst")
        if isinstance(dst, tuple) and dst[0].ports[dst[1]].get("group") == UPKEEP_GROUP:
            p = dst[0]
            if any(u["item"] == it for r in p.recipes for u in (r.get("rules") or {}).get("upkeep", []) or []):
                return upkeep_key(it)
        return it

    def _propagate(self, lines):
        """흐름 계산(고정점 반복): 설비 가동률 = 입력 공급/수요의 최솟값(최대 1)."""
        util = {uid: 1.0 for uid in self.placed}
        flow = {ln["id"]: 0.0 for ln in lines}
        cap = {ln["id"]: (BELT_PPM if ln["lane"] == "belt" else PIPE_PPM) for ln in lines}
        self._zone_conversions()
        for _ in range(60):
            new = {}
            for ln in lines:
                src = ln.get("src")
                if src == "external":
                    v = float(ln["spec"].get("rate", cap[ln["id"]]))
                elif isinstance(src, tuple):
                    p = src[0]
                    v = self._out_flow(p, ln, util, flow)
                else:
                    v = 0.0
                new[ln["id"]] = min(v, cap[ln["id"]])
                ln["offered"] = v
            for p in self.placed.values():
                net = self._net(p)
                need = {k: -v for k, v in net.items() if v < 0}
                if not need:
                    continue
                supply: dict = {}
                for ln in self.by_dst.get(p.uid, []):
                    it = self._arrive_item(ln)
                    supply[it] = supply.get(it, 0) + new[ln["id"]] * self._conv_rate(ln, it)
                u = min([1.0] + [supply.get(k, 0) / v for k, v in need.items()])
                util[p.uid] = max(0.0, u)
            if all(abs(new[k] - flow[k]) < 1e-9 for k in flow):
                flow = new
                break
            flow = new
        self.flow, self.util = flow, util
        rows = []
        for ln in lines:
            c = cap[ln["id"]]
            off = ln.get("offered", 0)
            if off > c + 1e-6 and self._absorbed(ln, cap):
                self.warn("벨트 포화" if ln["lane"] == "belt" else "파이프 포화",
                          f"{ln['id']}({ln['item']}) 앞 설비가 최대 {fmt(off)} PPM까지 낼 수 있으나 "
                          f"{'벨트' if ln['lane'] == 'belt' else '파이프'} {fmt(c)} PPM에 막힙니다. "
                          f"받는 설비의 소비가 그보다 적어 앞 설비가 느려질 뿐 계획 처리량에는 영향이 없습니다", ln["id"])
            elif off > c + 1e-6:
                self.err("처리량 초과", f"{ln['id']}({ln['item']}) 공급 {fmt(off)} PPM > {'벨트' if ln['lane'] == 'belt' else '파이프'} {fmt(c)} PPM", ln["id"],
                         [], f"{math.ceil(off / c - 1e-9)}줄 이상으로 나누세요(설비는 같은 품목을 연결된 출력 줄에 똑같이 나눔)")
            rows.append({"id": ln["id"], "item": ln["item"], "lane": ln["lane"], "ppm": flow[ln["id"]], "cap": c,
                         "len": len(ln["path"]), "converted": ln.get("converted")})
        # 정체(출력이 소비보다 많음): 받는 설비의 수요 대비
        for p in self.placed.values():
            net = self._net(p)
            for it, v in net.items():
                if v >= 0:
                    continue
                into = sum(flow[ln["id"]] * self._conv_rate(ln, it) for ln in self.by_dst.get(p.uid, [])
                           if self._arrive_item(ln) == it)
                if into > -v + 1e-6:
                    self.warn("정체", f"{self._name(p)}에 {it} {fmt(into)} PPM이 들어오지만 소비는 {fmt(-v)} PPM입니다. 앞 설비가 막혀 느려집니다", p.uid)
            if net and any(v < 0 for v in net.values()) and util[p.uid] < 1 - 1e-6:
                short = []
                for it, v in net.items():
                    if v >= 0:
                        continue
                    into = sum(flow[ln["id"]] * self._conv_rate(ln, it) for ln in self.by_dst.get(p.uid, [])
                               if self._arrive_item(ln) == it)
                    if into < -v - 1e-6:
                        short.append(f"{it} {fmt(into)}/{fmt(-v)}")
                self.warn("입력 부족", f"{self._name(p)} 가동률 {util[p.uid] * 100:.0f}%(입력 부족: {', '.join(short)} PPM)", p.uid)
        for key, ch in getattr(self, "channels", {}).items():
            inflow = sum(flow[x["id"]] for q in ch["in"] for x in self.by_dst.get(q.uid, []))
            cap = min(sum(len(q.ports) for q in ch["in"]), sum(len(q.ports) for q in ch["out"])) * PIPE_PPM
            if inflow > cap + 1e-6:
                self.err("암관 처리량", f"암관 link '{key}'에 {fmt(inflow)} PPM이 들어가지만 처리량은 {fmt(cap)} PPM"
                         f"(입구·출구 포트 수 중 작은 쪽 × 120)", key, [], "포트가 2개인 다중 암관을 쓰거나 암관 쌍을 하나 더 두세요")
        if getattr(self, "node_in", None) or getattr(self, "node_out", None):
            nin = self._node_in_flow(flow)
            if nin > NODE_MAX_IN_PPM + 1e-6:
                self.err("정수 노드 처리량", f"정수 노드로 보내는 오염수 {fmt(nin)} PPM > {fmt(NODE_MAX_IN_PPM)} PPM", "",
                         [], "넘는 오염수는 오염수 처리기나 오염수를 쓰는 반응기 레시피로 보내세요")
            self.report["purifier_node"] = {"in_ppm": nin, "out_ppm": min(nin, NODE_MAX_IN_PPM) / NODE_RATIO,
                                            "in_ports": sum(len(p.ports) for p in self.node_in),
                                            "out_ports": sum(len(p.ports) for p in self.node_out)}
        self._warehouse_flow(lines, flow)
        self.report["lines"] = rows
        self.report["machines"] = [
            {"uid": p.uid, "id": p.m["id"], "name": self._name(p), "x": p.x, "y": p.y, "rot": p.rot, "w": p.w, "h": p.h,
             "recipe": [r["id"] for r in p.recipes], "util": util[p.uid]}
            for p in self.placed.values()]

    def _out_flow(self, p, ln, util, flow):
        mid = p.m["id"]
        ins = self.by_dst.get(p.uid, [])
        inflow = sum(flow[x["id"]] for x in ins)
        if mid in SPLITTERS:
            return self._split_share(p, ln, inflow)
        if mid in CONVERGERS:
            return inflow
        if mid in ADMISSIONS:
            rate = p.spec.get("rate")
            return min(inflow, float(rate)) if rate else inflow
        if mid == PURIFIER_NODE:
            return sum(flow[x["id"]] for x in ins if x["item"] == "오염수") / 30.0
        if mid in CONDUIT_OUT and p in getattr(self, "natural_out", []):
            return float(ln["spec"].get("rate", PIPE_PPM))   # 자연채취: 줄의 rate(없으면 파이프 최대)
        if mid in CORES or mid == WH_OUT:
            # 창고에서 꺼냄: 출력 포트는 양을 정할 수 없어 늘 줄 최대로 내보낸다(적게 쓰려면 아이템 컨트롤 포트)
            return BELT_PPM if ln["lane"] == "belt" else PIPE_PPM
        if mid == STASH:
            # 버퍼로 쓰는 저장함(출력 줄이 있음): 받은 만큼 같은 품목 출력 줄로 나눠 냄
            same = [x for x in self.by_src.get(p.uid, []) if x["item"] == ln["item"]]
            return sum(flow[x["id"]] for x in ins if x["item"] == ln["item"]) / max(1, len(same))
        if mid in CONDUIT_OUT and p.spec.get("link") in getattr(self, "channels", {}):
            ch = self.channels[p.spec["link"]]
            inflow = sum(flow[x["id"]] for q in ch["in"] for x in self.by_dst.get(q.uid, []))
            cap = min(sum(len(q.ports) for q in ch["in"]), sum(len(q.ports) for q in ch["out"])) * PIPE_PPM
            outs = [x for q in ch["out"] for x in self.by_src.get(q.uid, [])]
            return min(inflow, cap) / max(1, len(outs))
        if mid in CONDUIT_OUT and p.spec.get("link") == NODE_LINK:
            outs = [x for q in self.node_out for x in self.by_src.get(q.uid, []) if x["item"] == NODE_OUT_ITEM]
            return min(self._node_in_flow(flow), NODE_MAX_IN_PPM) / NODE_RATIO / max(1, len(outs))
        net = self._net(p)
        v = net.get(ln["item"], 0.0)
        if v <= 0:
            return 0.0
        same = [x for x in self.by_src.get(p.uid, []) if x["item"] == ln["item"]]
        return v * util[p.uid] / max(1, len(same))

    def _line_cap(self, ln, depth=0) -> float:
        """줄이 받아 갈 수 있는 최대량: 컨트롤 포트(통과 속도)로 가면 그 속도, 분류기로 가면 그 출력들의 합, 그 밖은 무한."""
        d = ln.get("dst")
        if not isinstance(d, tuple) or depth > 32:
            return math.inf
        q = d[0]
        if q.m["id"] in ADMISSIONS and q.spec.get("rate"):
            return float(q.spec["rate"])
        if q.m["id"] in SPLITTERS:
            return sum(self._line_cap(x, depth + 1) for x in self.by_src.get(q.uid, []))
        return math.inf

    def _split_share(self, p, ln, inflow) -> float:
        """분류기 분배: 똑같이 나누되, 컨트롤 포트 속도에 막힌 줄의 남는 몫은 나머지 줄로 간다(물 채우기).
        예: 자연채취 120 → 분류기·속도 조절로 60·54·6."""
        outs = self.by_src.get(p.uid, [])
        if not outs:
            return 0.0
        ids = [x["id"] for x in outs]
        share = dict(zip(ids, self._fill(inflow, [self._line_cap(x) for x in outs])))
        return share.get(ln["id"], 0.0)

    @staticmethod
    def _fill(inflow: float, caps: list) -> list:
        """물 채우기: inflow 를 똑같이 나누되 cap 보다 작게 받는 줄은 cap 만, 남는 몫은 나머지 줄로. caps 순서대로 돌려준다."""
        out = [0.0] * len(caps)
        left, open_ = inflow, sorted(range(len(caps)), key=lambda i: caps[i])
        while open_:
            each = left / len(open_)
            i = open_[0]
            if caps[i] < each:
                out[i] = caps[i]
                left -= caps[i]
                open_.pop(0)
                continue
            for j in open_:
                out[j] = each
            break
        return out

    # -- 5. 환경 -------------------------------------------------------------
    def _zone_conversions(self):
        """명/회/형 영역: 완전 중첩 검사와 영역을 지나는 벨트의 변환율."""
        if hasattr(self, "zones"):
            return
        rects: dict = {}
        for p in self.placed.values():
            if p.m["id"] not in SPAWNERS:
                continue
            env_ranges = [r for r in p.ranges if r["kind"] == "env"]
            modes = p.spec.get("mode") or []
            modes = [modes] if isinstance(modes, str) else modes
            if len(modes) != len(env_ranges):
                self.err("명회로 모드", f"{self._name(p)}는 영역 {len(env_ranges)}개라 mode 도 {len(env_ranges)}개 필요합니다(ming|hui)", p.uid)
                modes = (modes + ["ming"] * len(env_ranges))[:len(env_ranges)]
            for r, md in zip(env_ranges, modes):
                if md not in ("ming", "hui"):
                    self.err("명회로 모드", f"{self._name(p)} mode '{md}'는 ming 또는 hui 여야 합니다", p.uid)
                    continue
                rects.setdefault(r["rect"], []).append((p, md))
        keys = list(rects)
        for i, a in enumerate(keys):
            for b in keys[i + 1:]:
                if rect_cells(a) & rect_cells(b):
                    self.err("부분 중첩", f"명회로 영역 {a}와 {b}가 일부만 겹칩니다. 완전 중첩(같은 5×5)만 가능합니다",
                             ", ".join(sorted({p.uid for p, _ in rects[a] + rects[b]})))
        zones = []
        for r, lst in rects.items():
            nm = sum(md == "ming" for _, md in lst)
            nh = sum(md == "hui" for _, md in lst)
            n = nm + nh
            z = {"rect": r, "ming": nm, "hui": nh, "spawners": [p.uid for p, _ in lst]}
            if n > 4:
                self.err("중첩 초과", f"영역 {r}에 {n}층 > 최대 4층", ", ".join(z["spawners"]))
                z.update(kind=None, p=0.0)
            elif nm and nh:
                if nm != nh:
                    self.err("형 영역 불균형", f"영역 {r}: 명 {nm} + 회 {nh}. 형 영역은 명=회(1+1 또는 2+2)만 가능합니다",
                             ", ".join(z["spawners"]))
                    z.update(kind=None, p=0.0)
                else:
                    z.update(kind="heng", level=nm, p=HENG_P[nm])
            else:
                z.update(kind="ming" if nm else "hui", level=n, p=ENV_P[n])
            zones.append(z)
        self.zones = zones
        for ln in self.lines:
            if ln["lane"] != "belt" or not ln.get("path"):
                continue
            for z in zones:
                if not z.get("kind"):
                    continue
                tiles = len(set(ln["path"]) & rect_cells(z["rect"]))
                if not tiles:
                    continue
                to = ENV_CONVERT[z["kind"]].get(ln["item"])
                if not to:
                    continue
                n_try = tiles / 5.0
                c = 1 - (1 - z["p"]) ** n_try
                ln["converted"] = {"to": to, "rate": c, "tiles": tiles, "zone": z["rect"], "kind": z["kind"]}

    def _conv_rate(self, ln, item):
        conv = ln.get("converted")
        if conv and conv["to"] == item:
            return conv["rate"]
        return 1.0

    def _environments(self):
        # 명회로 식양 기체 공급, 변환율 경고
        for p in self.placed.values():
            if p.m["id"] in SPAWNERS | {VAPORIZER}:
                gas_in = sum(self.flow.get(ln["id"], 0) for ln in self.by_dst.get(p.uid, []))
                if gas_in < ENV_MIN_GAS - 1e-6:
                    self.err("환경 기체 부족", f"{self._name(p)} 기체 공급 {fmt(gas_in)} PPM < 6 PPM. 환경이 생기지 않습니다", p.uid)
        for ln in self.lines:
            conv = ln.get("converted")
            if conv and conv["rate"] < 1 - 1e-9:
                self.warn("부분 변환", f"{ln['id']}: {ENV_KO[conv['kind']]} 영역 {conv['tiles']}칸 통과, 변환율 {conv['rate'] * 100:.1f}%. "
                          "미변환분은 컨트롤 포트로 걸러 되돌려야 합니다", ln["id"])
        self.report["zones"] = [{**z, "rect": list(z["rect"])} for z in self.zones]
        # 기체 분산기 환경
        env_cells: dict = {"stable": set(), "acid": set()}
        for p in self.placed.values():
            if p.m["id"] != VAPORIZER:
                continue
            gas = p.spec.get("gas") or next((ln["item"] for ln in self.by_dst.get(p.uid, [])), None)
            env = DISPERSER_GAS.get(gas)
            if not env:
                self.err("기체 분산기 기체", f"{self._name(p)}의 기체 '{gas}'로는 환경이 생기지 않습니다(비활성 기체/산성 기체)", p.uid)
                continue
            for r in p.ranges:
                env_cells[env] |= rect_cells(r["rect"])
        both = env_cells["stable"] & env_cells["acid"]
        if both:
            self.err("환경 겹침", f"안정 환경과 산성 환경이 {len(both)}칸 겹칩니다(예: {sorted(both)[0]})")
        for p in self.placed.values():
            for r in p.recipes:
                env = r.get("env")
                if env and not p.cells <= env_cells[env]:
                    self.err("환경 밖", f"{self._name(p)}의 '{r['id']}'는 {ENV_KO[env]} 환경 내에서만 가능합니다. "
                             f"설비 전체가 기체 분산기 범위 안에 있어야 합니다", p.uid)
        self.report["env_cells"] = {k: len(v) for k, v in env_cells.items()}

    # -- 4. 전력 -------------------------------------------------------------
    def _in_ring(self, p) -> bool:
        """설비 전체가 거점 테두리(부지 밖)에 있는가. 부지에 걸친 설비는 부지 안 설비로 보고 엄격히 검사한다."""
        W, H = getattr(self, "area_wh", (None, None))
        if not getattr(self, "base", None) or W is None:
            return False
        return all(not (0 <= c[0] < W and 0 <= c[1] < H) for c in p.cells)

    def _power(self):
        covered = set()
        for p in self.placed.values():
            if p.m["id"] == POLE:
                for r in p.ranges:
                    covered |= rect_cells(r["rect"])
        demand = 0.0
        ring_unchecked = []
        for p in self.placed.values():
            pw = max([r.get("power") or 0 for r in p.recipes] + [p.m.get("power", 0)])
            if pw <= 0:
                continue
            demand += pw * (1.0 if p.spec.get("always_on", True) else self.util.get(p.uid, 1.0))
            if self._in_ring(p):
                # 테두리(부지 밖) 설비는 전력 범위를 엄격히 보지 않는다. 소비 전력만 수지에 넣는다
                ring_unchecked.append(p.uid)
                continue
            if not p.cells & covered:
                self.err("전력 미연결", f"{self._name(p)}({fmt(pw)})가 전력 기둥 범위 밖입니다", p.uid, [],
                         f"전력 기둥(2×2)은 자기 왼쪽 위 칸 (x, y) 기준 x-5~x+6, y-5~y+6 을 덮습니다. "
                         f"{self._name(p)}(차지 칸 {self._rect(p)})의 한 칸이라도 들어가게 기둥을 두세요(efcli poles 로 자동 제안)")
        gen = float(self.L.get("power", {}).get("base", BASE_POWER)) + float(self.L.get("power", {}).get("extra", 0))
        banks = []
        for p in self.placed.values():
            if p.m["id"] != BANK:
                continue
            item = p.spec.get("item")
            fp = self._fuel_power(item)
            if fp is None:
                self.err("열에너지 뱅크", f"{self._name(p)}의 item '{item}'은 배터리가 아닙니다", p.uid)
                continue
            u = self.util.get(p.uid, 1.0)
            gen += fp * u
            banks.append({"uid": p.uid, "item": item, "power": fp * u})
        self.report["power"] = {"demand": demand, "generated": gen, "banks": banks, "ring_unchecked": ring_unchecked}
        if demand > gen + 1e-6:
            self.err("전력 부족", f"소비 {fmt(demand)} > 발전 {fmt(gen)}")

    def _fuel_power(self, item):
        for r in self.recipe_list:
            if item and any(o["item"] == item for o in r.get("outputs") or []) and (r.get("rules") or {}).get("fuel_power"):
                return float(r["rules"]["fuel_power"])
        return None

    # -- 6. 지역 -------------------------------------------------------------
    def _natural_items(self) -> set:
        """자연채취 자원(암관으로 들여올 수 있음): 지역 채취 상한 중 기체 수집기 품목 + 상한 없는 액체."""
        reg = self.regions.get(self.region) or {}
        out = {it for it, v in reg.get("extraction_ppm", {}).items() if "기체 수집기" in (v.get("machine") or "")}
        return out | set(reg.get("unlimited", []))

    def _region(self):
        reg = self.regions.get(self.region)
        if reg is None:
            self.err("지역", f"regions.json 에 없는 지역 '{self.region}'")
            return
        lim = reg.get("extraction_ppm", {})
        unlimited = set(reg.get("unlimited", []))
        used: dict = {}
        for p in self.placed.values():
            for r in p.recipes:
                if r["kind"] != "extract":
                    continue
                it = r["outputs"][0]["item"]
                used[it] = used.get(it, 0) + r["outputs"][0]["qty"] * 60 / r["time_s"]
        flow = getattr(self, "flow", {})
        for p in getattr(self, "natural_out", []):   # 암관으로 들여온 자연채취 자원
            for ln in self.by_src.get(p.uid, []):
                used[ln["item"]] = used.get(ln["item"], 0) + flow.get(ln["id"], 0.0)
        rows = []
        for it, v in sorted(used.items()):
            cap = None if it in unlimited else lim.get(it, {}).get("ppm", 0.0)
            rows.append({"item": it, "ppm": v, "limit": cap})
            if cap is not None and v > cap + 1e-6:
                self.err("채취 상한", f"{it} {fmt(v)} PPM > {self.region} 상한 {fmt(cap)} PPM")
        self.report["extraction"] = rows
        self._natural_excess()

    def _natural_excess(self):
        """자연채취 출구는 최소로.
        기체: 필요 출구 = ⌈합계 ÷ 120⌉(출구 한 개는 파이프 120까지). 거점 채취 지점 수(data/bases.json natural_gas:
        고농도 high × 20 + 저농도 low × 10, 어떻게 합칠지는 사용자가 정함)가 있으면 합계 ≤ 지점 합, 출구 수 ≤ 지점 수가
        아니면 오류. 출구가 흘리려는 양 = 그 양 이상으로 지점을 모은 가장 작은 합(컨트롤 포트 검사에 씀).
        액체: 30 배수로 깔끔하게 쓰도록 ⌈합계 ÷ 120⌉과 ⌈받는 설비 수 ÷ 4⌉ 중 큰 값까지."""
        flow = getattr(self, "flow", {})
        gas = {it for it, v in ((self.regions.get(self.region) or {}).get("extraction_ppm") or {}).items()
               if "기체 수집기" in (v.get("machine") or "")}
        veins = (self.base or {}).get("natural_gas")
        bname = (self.base or {}).get("name_ko") or (self.base or {}).get("id", "")
        by_item: dict = {}
        for p in getattr(self, "natural_out", []):
            for ln in self.by_src.get(p.uid, []):
                d = by_item.setdefault(ln["item"], {"outlets": {}, "ppm": 0.0})
                d["outlets"][p.uid] = d["outlets"].get(p.uid, 0.0) + flow.get(ln["id"], 0.0)
                d["ppm"] += flow.get(ln["id"], 0.0)
        self.natural_excess = 0
        rows = []
        out_max: dict = {}      # 출구 uid → 그 출구가 흘리려는 양(모은 지점 합, 없으면 파이프 최대)
        for it, d in sorted(by_item.items()):
            n = len(d["outlets"])
            for uid in d["outlets"]:
                out_max[uid] = PIPE_PPM
            need = max(1, math.ceil(d["ppm"] / PIPE_PPM - 1e-9))
            users = sum(1 for q in self.placed.values() if any(io["item"] == it for r in q.recipes for io in r["inputs"]))
            row = {"item": it, "outlets": n, "need": need, "ppm": round(d["ppm"], 4), "users": users}
            if it not in gas:
                need = row["need"] = max(need, math.ceil(users / 4))
            elif veins is not None:
                pt = veins.get(it) or {}
                hi, lo = int(pt.get("high", 0)), int(pt.get("low", 0))
                total = GAS_HIGH_PPM * hi + GAS_LOW_PPM * lo
                row.update(points_high=hi, points_low=lo, points_ppm=total)
                if total <= 0:
                    self.err("거점 채취 지점 없음", f"{bname}에는 {it} 채취 지점이 없습니다(자연채취 출구 {n}개)",
                             ", ".join(sorted(d["outlets"])), [], "그 기체가 있는 거점에서 만들거나, 고체-기체 전환기 등으로 만드세요")
                elif d["ppm"] > total + 1e-6:
                    self.err("거점 채취 상한", f"{it} {fmt(d['ppm'])} PPM > {bname} 채취 지점 합 {fmt(total)} PPM"
                             f"(고농도 {hi}곳 × {GAS_HIGH_PPM:g} + 저농도 {lo}곳 × {GAS_LOW_PPM:g})", ", ".join(sorted(d["outlets"])), [])
                elif n > hi + lo:
                    self.err("채취 지점 초과", f"{it}: 자연채취 출구 {n}개 > {bname} 채취 지점 {hi + lo}곳(출구마다 지점 1곳 이상)",
                             ", ".join(sorted(d["outlets"])), [], "분류기·컨트롤 포트로 나눠 쓰세요")
                for uid, f in d["outlets"].items():
                    sup = gas_supply(f, hi, lo)
                    if sup is not None:
                        out_max[uid] = min(sup, PIPE_PPM)
            rows.append(row)
            if n > need:
                self.natural_excess += n - need
                how = ("파이프 분류기와 컨트롤 포트(통과 속도)로 나눠 쓰세요. 예: 출구 120 → 분류기 → 60·54·6. 멀면 거점 안 암관 짝으로 옮김"
                       if it in gas else "30 배수로 나눠 쓰고, 설비 4대마다 출구 1개 정도로 분류기를 쓰세요")
                self.warn("자연채취 출구 과다", f"{it}: 자연채취 출구 {n}개 > 필요 {need}개(합계 {fmt(d['ppm'])} PPM"
                          + ("" if it in gas else f", 받는 설비 {users}대") + ")",
                          ", ".join(sorted(d["outlets"])), [], how)
        self.report["natural_outlets"] = rows
        self._limit_check(out_max)

    def _limit_check(self, out_max: dict):
        """파이프·벨트는 기본적으로 최대 유량으로 흘리려 한다. 자연채취 출구가 제 최대(그 양 이상으로 모은
        채취 지점 합, 없으면 120)보다 적게 흘려야 하면, 출구에서 받는 설비로 가는 모든 길이 컨트롤 포트(통과 속도)를 거쳐야 한다."""
        flow = getattr(self, "flow", {})

        def open_paths(ln, depth=0):
            d = ln.get("dst")
            if not isinstance(d, tuple) or depth > 32:
                return []
            q = d[0]
            if q.m["id"] in ADMISSIONS and q.spec.get("rate"):
                return []
            if q.m["id"] in SPLITTERS | CONVERGERS:
                return [x for y in self.by_src.get(q.uid, []) for x in open_paths(y, depth + 1)]
            return [ln["id"]]

        # 창고 출력 포트·코어 출력은 양을 정할 수 없고 늘 줄 최대(벨트 30)로 내보낸다.
        # 받는 설비가 그보다 적게 쓰면(정체) 그 길에 아이템 컨트롤 포트가 있어야 한다.
        by_id = {x["id"]: x for x in self.lines}

        def stalled(lid):
            x = by_id[lid]
            q = x["dst"][0]
            it = self._arrive_item(x)
            use = -self._net(q).get(it, 0.0)
            if use <= 1e-9:
                return False
            into = sum(flow.get(y["id"], 0.0) * self._conv_rate(y, it) for y in self.by_dst.get(q.uid, [])
                       if self._arrive_item(y) == it)
            return into > use + 1e-6
        for p in self.placed.values():
            if p.m["id"] not in {WH_OUT} | CORES:
                continue
            for ln in self.by_src.get(p.uid, []):
                cap = BELT_PPM if ln["lane"] == "belt" else PIPE_PPM
                r = ln["spec"].get("rate")
                if r is not None and float(r) < cap - 1e-9:
                    self.err("출력 포트 양 설정 불가", f"{ln['id']}({ln['item']}): {self._name(p)}는 꺼내는 양을 정할 수 없어 "
                             f"늘 {fmt(cap)} PPM으로 내보냅니다(줄의 rate {fmt(float(r))}는 쓰이지 않음)", ln["id"], [],
                             "줄의 rate를 지우고, 적게 꺼내려면 아이템 컨트롤 포트(rate = 꺼낼 양)를 줄 중간 직선 칸에 넣으세요")
                bad = [x for x in open_paths(ln) if stalled(x)]
                if bad:
                    self.err("컨트롤 포트 필요", f"{ln['item']}: {self._name(p)}는 {fmt(cap)} PPM을 다 흘리려 하는데 받는 설비가 "
                             f"그보다 적게 씁니다. 받는 쪽 길에 아이템 컨트롤 포트가 있어야 합니다(없는 줄: {', '.join(bad)})",
                             p.uid, [], "아이템 컨트롤 포트(rate = 꺼낼 양)를 줄 중간 직선 칸에 넣으세요")
        for p in getattr(self, "natural_out", []):
            m = out_max.get(p.uid, PIPE_PPM)
            for ln in self.by_src.get(p.uid, []):
                f = flow.get(ln["id"], 0.0)
                if f >= m - 1e-6:
                    continue
                bad = open_paths(ln)
                if bad:
                    self.err("컨트롤 포트 필요", f"{ln['item']}: 자연채취 출구 {p.uid}는 {fmt(m)} PPM을 다 흘리려 합니다. "
                             f"{fmt(f)} PPM으로 줄이려면 받는 쪽 길마다 파이프 컨트롤 포트가 있어야 합니다(없는 줄: {', '.join(bad)})",
                             p.uid, [], "파이프 컨트롤 포트(rate = 그 설비 몫)를 줄 중간 직선 칸에 넣으세요. 줄 앞뒤 끝에 두면 보기 좋습니다")

    # -- 점수 ----------------------------------------------------------------
    SCORE_WEIGHTS = {"area": 1.0, "belt_cells": 1.0, "pipe_cells": 1.0, "bridges": 6.0, "poles": 4.0,
                     "straddle": 50.0, "ring": 30.0, "ring_conduit": 50.0, "zone_waste": 2.0, "natural_excess": 50.0,
                     "target_shortfall_ppm": 100.0}

    def _zone_waste(self) -> int:
        """명회로 영역 낭비 칸: 영역(5×5, 겹쳐 쌓은 것은 하나)마다
        변환 대상 품목을 실은 벨트가 지나지 않는 칸 수. 다른 설비·파이프가 차지한 칸도 낭비로 센다."""
        waste = 0
        for z in getattr(self, "zones", []):
            cells = rect_cells(z["rect"])
            conv = ENV_CONVERT.get(z.get("kind")) or {}
            used = set()
            for ln in self.lines:
                if ln["lane"] == "belt" and ln.get("item") in conv:
                    used |= set(ln["path"]) & cells
            waste += len(cells) - len(used)
        return waste

    def _score(self):
        """배치안 비교용 점수. 오류 0 이 먼저이고, 그다음 cost 가 낮을수록 좋다.
        cost = 사용 면적(모든 설비·줄·기둥을 감싸는 사각형) + 벨트 칸 + 파이프 칸 + 6×브릿지 + 4×전력 기둥
               + 50×부지 경계에 걸친 설비 + 30×테두리(부지 밖)에 놓은 설비(부득이할 때만 밖에) + 50×테두리 암관
               + 50×자연채취 출구 과다 + 2×명회로 영역 낭비 칸(5×5 영역에서 변환 대상 품목 벨트가 지나지 않는 칸, 겹친 영역은 하나로)
               + 100×목표 미달 PPM(layout 에 "targets" 가 있을 때)."""
        cells = set()
        for p in self.placed.values():
            if p.m["id"] not in CORES | {BUS_SEG, BUS_SRC}:   # 코어·창고 라인은 원래 있는 시설이라 면적에서 뺀다
                cells |= p.cells
        belt = pipe = 0
        for ln in self.lines:
            cells |= set(ln["path"])
            if ln["lane"] == "belt":
                belt += len(ln["path"])
            else:
                pipe += len(ln["path"])
        if cells:
            xs, ys = [c[0] for c in cells], [c[1] for c in cells]
            bbox = {"x": min(xs), "y": min(ys), "w": max(xs) - min(xs) + 1, "h": max(ys) - min(ys) + 1}
        else:
            bbox = {"x": 0, "y": 0, "w": 0, "h": 0}
        wh = self.report.get("warehouse") or {}
        out_ext, in_ext = dict(wh.get("in_ppm", {})), dict(wh.get("out_ppm", {}))
        targets = self.L.get("targets") or {}
        shortfall = {it: max(0.0, float(v) - out_ext.get(it, 0.0)) for it, v in targets.items()}
        bridges = sum(1 for p in self.placed.values() if p.m["id"] in BRIDGES)
        poles = sum(1 for p in self.placed.values() if p.m["id"] == POLE)
        machines = sum(1 for p in self.placed.values() if p.m["id"] not in BRIDGES and p.m["id"] != POLE)
        pw = self.report.get("power") or {}
        parts = {"area": bbox["w"] * bbox["h"], "belt_cells": belt, "pipe_cells": pipe, "bridges": bridges,
                 "poles": poles, "straddle": len(getattr(self, "straddle", [])),
                 "ring": sum(1 for p in self.placed.values() if self._in_ring(p) and p.m["id"] not in CONDUIT_IN | CONDUIT_OUT),
                 "ring_conduit": sum(1 for p in self.placed.values() if self._in_ring(p) and p.m["id"] in CONDUIT_IN | CONDUIT_OUT),
                 "zone_waste": self._zone_waste(),
                 "natural_excess": getattr(self, "natural_excess", 0),
                 "target_shortfall_ppm": sum(shortfall.values())}
        cost = sum(self.SCORE_WEIGHTS[k] * v for k, v in parts.items())
        utils = [u for uid, u in getattr(self, "util", {}).items()
                 if self.placed.get(uid) and self.placed[uid].recipes]
        self.report["score"] = {
            "errors": sum(1 for i in self.issues if i.level == "error"),
            "warnings": sum(1 for i in self.issues if i.level == "warn"),
            "cost": round(cost, 2), "parts": parts, "weights": dict(self.SCORE_WEIGHTS),
            "bbox": bbox, "machines": machines,
            "outputs_ppm": {k: round(v, 4) for k, v in sorted(out_ext.items())},
            "inputs_ppm": {k: round(v, 4) for k, v in sorted(in_ext.items())},
            "targets_ppm": targets, "shortfall_ppm": {k: round(v, 4) for k, v in shortfall.items() if v > 1e-6},
            "min_util": round(min(utils), 4) if utils else None,
            "power_margin": round(pw.get("generated", 0) - pw.get("demand", 0), 3) if pw else None,
        }
        self.report["score"]["points"] = {k: round(self.SCORE_WEIGHTS[k] * v, 4) for k, v in parts.items()}

    # -- 기타 ----------------------------------------------------------------
    def _name(self, p):
        n = (p.m.get("name_ko") or [p.m.get("name_en") or p.m["id"]])[0]
        return f"{n}[{p.uid}]"


def validate_layout(layout: dict, data_dir: Path | None = None) -> dict:
    recipes, regions = D.load(data_dir)
    machines = load_machines(data_dir)
    v = Validator(layout, machines, recipes, regions, D.load_bases(data_dir))
    res = v.run()
    res["_validator"] = v
    return res


COST_LABEL = [("area", "면적", "칸"), ("belt_cells", "벨트", "칸"), ("pipe_cells", "파이프", "칸"), ("bridges", "다리", "개"),
              ("poles", "기둥", "개"), ("straddle", "경계 걸침", "대"), ("ring", "테두리 설비", "대"),
              ("ring_conduit", "테두리 암관", "개"), ("zone_waste", "명회로 낭비", "칸"),
              ("natural_excess", "자연채취 출구 과다", "개"),
              ("target_shortfall_ppm", "목표 미달", " PPM")]


def score_breakdown(sc: dict, all_parts: bool = False) -> list[str]:
    """cost 성분: '면적 24×23=552점', '다리 4×6=24점' … (값이 0인 항목은 all_parts 일 때만)."""
    p, w = sc["parts"], sc["weights"]
    out = []
    for k, name, unit in COST_LABEL:
        val = p.get(k, 0)
        if not val and not all_parts:
            continue
        pts = w[k] * val
        if k == "area":
            out.append(f"면적 {sc['bbox']['w']}×{sc['bbox']['h']}={fmt(pts)}점")
        elif w[k] == 1:
            out.append(f"{name} {fmt(val)}{unit}={fmt(pts)}점")
        else:
            out.append(f"{name} {fmt(val)}{unit}×{fmt(w[k])}={fmt(pts)}점")
    return out or ["0점"]


def render_text(res: dict) -> str:
    L = ["검증 통과" if res["ok"] else f"검증 실패: 오류 {len(res['errors'])}건"]
    for i in res["errors"]:
        L.append("  " + Issue(**i).text())
    if res["warnings"]:
        L.append(f"경고 {len(res['warnings'])}건")
        for i in res["warnings"]:
            L.append("  " + Issue(**i).text())
    rep = res["report"]
    sc = res.get("score")
    if sc:
        p = sc["parts"]
        L.append(f"점수 cost {fmt(sc['cost'])} (참고값, 낮을수록 좋음) = " + " + ".join(score_breakdown(sc)))
        if sc["outputs_ppm"]:
            L.append("  창고로 들어감(반출): " + ", ".join(f"{k} {fmt(v)}" for k, v in sc["outputs_ppm"].items()))
        if sc["inputs_ppm"]:
            L.append("  창고에서 나옴(공급): " + ", ".join(f"{k} {fmt(v)}" for k, v in sc["inputs_ppm"].items()))
    if rep.get("feedback"):
        from . import feedback as FB
        L.extend(FB.render(rep["feedback"]))
    if rep.get("power"):
        pw = rep["power"]
        L.append(f"전력: 소비 {fmt(pw['demand'])} / 발전 {fmt(pw['generated'])}")
    for ln in rep.get("lines", []):
        conv = ln.get("converted")
        extra = f", {ENV_KO[conv['kind']]} 영역 변환 {conv['rate'] * 100:.0f}% → {conv['to']}" if conv else ""
        L.append(f"  {ln['id']}: {ln['item']} {fmt(ln['ppm'])}/{fmt(ln['cap'])} PPM{extra}")
    for z in rep.get("zones", []):
        kind = ENV_KO.get(z.get("kind"), "무효")
        L.append(f"  명회로 영역 {tuple(z['rect'])}: {kind} (명 {z['ming']}, 회 {z['hui']}), 시도당 {z.get('p', 0) * 100:.0f}%")
    for r in rep.get("extraction", []):
        L.append(f"  채취 {r['item']}: {fmt(r['ppm'])} / {'-' if r['limit'] is None else fmt(r['limit'])} PPM")
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(prog="efcli validate", description="배치 검증기")
    ap.add_argument("layout", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--prev", type=Path, help="이전 시도 layout.json: 층마다 변화, 움직인 설비, 길이가 바뀐 줄을 함께 보여 줌")
    a = ap.parse_args(argv)
    layout = json.loads(a.layout.read_text(encoding="utf-8"))
    res = validate_layout(layout)
    res.pop("_validator", None)
    cmp_lines = []
    if a.prev:
        from . import feedback as FB
        prev_layout = json.loads(a.prev.read_text(encoding="utf-8"))
        prev = validate_layout(prev_layout)
        prev.pop("_validator", None)
        cmp_lines = FB.compare(res, prev, layout, prev_layout)
        res["compare"] = cmp_lines
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1, default=list))
    else:
        sys.stdout.write(render_text(res) + "".join(x + "\n" for x in cmp_lines))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
