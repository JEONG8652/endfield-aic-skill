"""자동 배치기 (2단계-3, 1차: 표준 라이브러리 휴리스틱).

입력(배치 요청 JSON):
  {"name": "...", "region": "4번 협곡",
   "machines": [{"recipe": "<레시피 id>", "count": 2, "util": 0.83, "id": "<설비 id, 생략 가능>"}],
                                                  # util: 가동률(기본 1). rates 의 count / count_int
   "area": {"w": 40, "h": 40, "blocked": []}      # 생략하면 필요한 만큼
   "options": {"replicate": true}}                # 대수의 최대공약수만큼 같은 단위를 복제
출력: layout.json (validate 를 통과한 것만 결과로 낸다)

순서
  1. 단위: 대수를 최대공약수로 나눠 반복 단위를 만든다(같은 단위를 옆으로 복제).
  2. 배선 계획: 품목마다 생산 설비 → 소비 설비 줄을 정한다. 검증기 규칙(설비는 같은 품목을 연결된
     출력 줄에 똑같이 나눔)을 지키도록 생산 설비마다 줄 수를 고르고 소비 설비 수요에 맞게 묶는다.
     소비 설비가 받는 양이 수요의 -5%~+10% 안이면 그대로 두고(가동률이 조금 낮거나 '정체' 경고),
     더 모자라면 외부 공급 줄, 남으면 외부 반출 줄을 만든다(네 가장자리 어디든).
     상시 소모(전환기의 식양 기체 6 PPM 등)는 전용 포트(consume_input)로 따로 받고, 자기 출력을
     자기에게 되돌리지 않는다(처음에 시작하지 못함) → 외부 공급.
  3. 놓기: 공정 단계별로 위에서 아래로 줄을 세운다(입력 포트가 위, 출력 포트가 아래를 보게 회전).
     단계 배정(ASAP/ALAP) × 단계 안 순서 후보를 실제로 배선해 보고 브릿지·길이·면적이 가장 작은 것을 고른다.
  4. 경로: 줄마다 A* 탐색(꺾임 벌점). 같은 종류의 직선 구간과 직각으로 만나면 브릿지로 건넌다.
     벨트와 파이프는 같은 칸에 겹쳐 지나도 된다(다른 종류의 브릿지 칸은 제외). 막히면 부딪치는 줄을 뜯어내고 다시 놓는다
     (rip-up and reroute, 경합 칸에 이력 벌점).
  5. 전력 기둥: 남은 2×2 자리에 탐욕적으로 놓아 모든 전력 설비를 덮는다.
  6. validate. 실패하면 간격을 넓혀 다시 한다. 같은 입력이면 같은 결과.

1차 범위 밖: 명회로·기체 분산기 영역, 열에너지 뱅크(발전분은 외부 공급 전력으로 넣음), 정수 노드,
분류기·합류기 자동 삽입. --from-rates 는 이것들을 빼고 뺀 목록을 알려 준다.
"""
from __future__ import annotations

import argparse
import heapq
import json
import math
import time
import sys
from dataclasses import dataclass, field
from functools import reduce
from itertools import product
from pathlib import Path

from . import data as D
from . import validate as V
from .validate import (BELT_PPM, BRIDGES, BUS_SEG, BUS_SRC, DIRS, FACES, OPP, PIPE_PPM, POLE, UPKEEP_GROUP, WH_IN, WH_OUT,
                       has_upkeep_port, load_machines, place, upkeep_key, validate_layout)

CAP = {"belt": BELT_PPM, "pipe": PIPE_PPM}
EPS = 1e-6
class LayoutError(Exception):
    pass


# ---------------------------------------------------------------------------
# 데이터
# ---------------------------------------------------------------------------

def item_lane(item: str) -> str:
    return "belt" if D.phase(item) == "solid" else "pipe"


def _group_takes(group: str, item: str) -> bool:
    ph = D.phase(item)
    g = (group or "").split("_")[0]
    return {"item": ph == "solid", "gas": ph == "gas", "liquid": ph == "liquid",
            "fluid": ph != "solid"}.get(g, True)


def pick_machine(recipe: dict, machines: dict) -> str | None:
    """레시피의 설비 이름(name_ko)이 같은 설비 중, 입출력 품목을 받을 포트(종류·방향·포트 묶음 이름)가 모두
    있는 것. 여럿이면 남는 포트가 가장 적은 것(예: 성형기 일반형 vs 기체 입력형)."""
    best = None
    for k, m in machines.items():
        if recipe["machine"] not in (m.get("name_ko") or []):
            continue
        ports = [p for p in m["ports"] if p.get("group") != UPKEEP_GROUP]
        ios = [(io["item"], "input") for io in recipe["inputs"]] + [(io["item"], "output") for io in recipe["outputs"]]
        if not all(any(p["dir"] == d and p["lane"] == item_lane(it) and _group_takes(p.get("group"), it) for p in ports)
                   for it, d in ios):
            continue
        used = {(item_lane(it), d) for it, d in ios}
        spare = sum(1 for p in ports if (p["lane"], p["dir"]) not in used)
        if best is None or spare < best[0]:
            best = (spare, k)
    return best[1] if best else None


def net_rates(recipe: dict, upkeep_port: bool = False) -> dict:
    """설비 1대 전속력 순 PPM. upkeep_port=True(전용 소모 포트가 있는 설비)면 상시 소모를 '유지:품목' 으로 따로 센다."""
    t = recipe.get("time_s") or 0
    net: dict = {}
    if t <= 0:
        return net
    for io in recipe["inputs"]:
        net[io["item"]] = net.get(io["item"], 0) - io["qty"] * 60 / t
    for io in recipe["outputs"]:
        net[io["item"]] = net.get(io["item"], 0) + io["qty"] * 60 / t * io.get("prob", 1.0)
    for u in (recipe.get("rules") or {}).get("upkeep", []) or []:
        key = upkeep_key(u["item"]) if upkeep_port else u["item"]
        net[key] = net.get(key, 0) - u["ppm"]
    return {k: v for k, v in net.items() if abs(v) > EPS}


def best_rot(m: dict) -> int:
    """입력 포트는 위(N), 출력 포트는 아래(S)를 보게 하는 회전. 파이프 포트는 좌우도 허용."""
    def score(rot):
        s = 0
        for p in m["ports"]:
            f = FACES[(FACES.index(p["face"]) + rot // 90) % 4]
            want = "N" if p["dir"] == "input" else "S"
            s += 2 if f == want else (1 if f not in (OPP[want],) else -1)
        return s
    return max((0, 90, 180, 270), key=lambda r: (score(r), -r))


# ---------------------------------------------------------------------------
# 1·2. 단위와 배선 계획
# ---------------------------------------------------------------------------

@dataclass
class Inst:
    uid: str
    mid: str
    recipe: str
    net: dict
    stage: int = 0
    x: int = 0
    y: int = 0
    rot: int = 0


@dataclass
class Plan:
    """한 줄: src/dst 는 Inst.uid 또는 'ext'."""
    id: str
    item: str
    lane: str
    src: str
    dst: str
    rate: float
    path: list = field(default_factory=list)
    src_port: int | None = None
    dst_port: int | None = None
    upkeep: bool = False      # 받는 쪽이 상시 소모 전용 포트(consume_input)


def port_count(m: dict, lane: str, direction: str, upkeep: bool = False) -> int:
    return sum(1 for p in m["ports"] if p["lane"] == lane and p["dir"] == direction
               and (p.get("group") == UPKEEP_GROUP) == upkeep)


UNDER = 0.05      # 소비 설비가 수요보다 이만큼(비율)까지 덜 받아도 외부 공급 줄을 따로 만들지 않음(가동률만 조금 낮아짐)
OVER = 0.10       # 수요보다 이만큼(비율)까지 더 받아도 됨(앞 설비가 조금 밀림: 검증기 '정체' 경고)
FLOW_TOL = 0.01   # PPM. 이보다 작은 차이는 반올림 오차로 본다
SEARCH_LIMIT = 20000


def _within(got, need):
    return need * (1 - UNDER) - FLOW_TOL <= got <= need * (1 + OVER) + FLOW_TOL


def plan_item(item, lane, producers, consumers, free_out, free_in):
    """한 품목의 줄 묶음. producers/consumers: [(uid, rate)], free_*: uid → 남은 포트 수.

    생산 설비 i 가 k_i 줄을 쓰면 줄마다 rate_i / k_i (검증기·게임의 같은 양 분배).
    소비 설비마다 받는 양이 수요의 -5%~+10% 안이면 그대로 두고, 더 모자라면 외부 공급 줄을 붙인다.
    남는 줄은 외부 반출. 비용 = (외부 공급 줄 수, 외부 반출 줄 수, 줄 수, 수요와의 차이).
    """
    cap = CAP[lane]
    producers = [(u, r) for u, r in producers if r > FLOW_TOL]
    consumers = [(u, d) for u, d in consumers if d > FLOW_TOL]
    best = None
    choices = []
    for uid, r in producers:
        lo = max(1, math.ceil(r / cap - 1e-9))
        hi = max(lo, min(free_out[uid], len(consumers) + 1))
        choices.append(list(range(lo, hi + 1)))
    combos = list(product(*choices)) if producers else [()]
    combos.sort(key=sum)
    for ks in combos[:400]:
        lines = []
        for (uid, r), k in zip(producers, ks):
            lines += [(uid, r / k)] * k
        res = _assign(lines, consumers, free_in, cap)
        if res is not None and (best is None or res[0] < best[0]):
            best = res
    if best is None:
        raise LayoutError(f"{item}: 포트 수 안에서 줄을 나눌 수 없습니다")
    return best[1]


def _assign(lines, consumers, free_in, cap):
    """줄(생산 쪽)을 소비 설비 또는 외부 반출에 묶는다. 반환: (비용, [(src, dst, rate)]) 또는 None."""
    need = {uid: d for uid, d in consumers}
    got = {uid: 0.0 for uid, _ in consumers}
    ports = {uid: free_in[uid] for uid, _ in consumers}
    order = sorted(range(len(lines)), key=lambda i: -lines[i][1])
    out, best, count = [], [None], [0]

    def finish():
        add, n_ext, err = [], 0, 0.0
        for uid, d in consumers:
            r = d - got[uid]
            if _within(got[uid], d):
                err += abs(r)
                continue
            if r < 0:
                return None          # 너무 많이 받음
            n = max(1, math.ceil(r / cap - 1e-9))
            if n > ports[uid]:
                return None
            add += [("ext", uid, r / n)] * n
            n_ext += n
        n_sink = sum(1 for o in out if o[1] == "ext")
        return (n_ext, n_sink, len(out) + len(add), round(err, 6)), out + add

    def rec(i):
        count[0] += 1
        if count[0] > SEARCH_LIMIT:
            return
        if i == len(order):
            f = finish()
            if f is not None and (best[0] is None or f[0] < best[0][0]):
                best[0] = (f[0], list(f[1]))
            return
        src, r = lines[order[i]]
        tried = set()
        for uid, d in sorted(consumers, key=lambda c: -(need[c[0]] - got[c[0]])):
            key = (round(got[uid], 4), ports[uid], round(need[uid], 4))
            if uid.split(UPK)[0] == src:
                continue   # 자기 출력을 자기 입력으로 되돌리면 처음에 시작하지 못한다
            if ports[uid] > 0 and got[uid] + r <= need[uid] * (1 + OVER) + FLOW_TOL and key not in tried:
                tried.add(key)
                got[uid] += r
                ports[uid] -= 1
                out.append((src, uid, r))
                rec(i + 1)
                out.pop()
                got[uid] -= r
                ports[uid] += 1
        out.append((src, "ext", r))   # 남는 몫은 외부 반출
        rec(i + 1)
        out.pop()

    rec(0)
    return best[0]


def build_units(req: dict, recipes: dict, machines: dict):
    specs = []
    for s in req["machines"]:
        r = recipes.get(s["recipe"])
        if not r:
            raise LayoutError(f"레시피 없음: {s['recipe']}")
        mid = s.get("id") or pick_machine(r, machines)
        if not mid or mid not in machines:
            raise LayoutError(f"{s['recipe']}: 설비 id 를 정할 수 없습니다. 'id' 를 지정하세요")
        specs.append((s["recipe"], mid, int(s.get("count", 1)), float(s.get("util", 1.0))))
    counts = [c for _, _, c, _ in specs if c > 0]
    g = reduce(math.gcd, counts) if (req.get("options", {}).get("replicate", True) and counts) else 1
    insts = []
    for rid, mid, c, util in specs:
        # 상시 소모(유지:)는 가동률과 상관없이 대당 일정(rates 의 정수 대수 기준 계산과 같음)
        net = {k: v if k.startswith(upkeep_key("")) else v * util
               for k, v in net_rates(recipes[rid], has_upkeep_port(machines[mid])).items()}
        for k in range(c // g):
            insts.append(Inst(f"{_short(recipes[rid])}{len(insts) + 1}", mid, rid, net))
    return insts, g


def _short(r):
    return r["machine"].split("(")[0].replace(" ", "")[:4]


UPK = "\t유지"   # plan_item 안에서 '설비의 상시 소모 포트' 를 일반 입력과 구분하는 꼬리표


def wiring(insts, machines):
    by = {i.uid: i for i in insts}
    items = sorted({k[len(upkeep_key("")):] if k.startswith(upkeep_key("")) else k for i in insts for k in i.net})
    free_out, free_in = {}, {}
    for i in insts:
        m = machines[i.mid]
        for lane in ("belt", "pipe"):
            free_out[(i.uid, lane)] = port_count(m, lane, "output")
            free_in[(i.uid, lane)] = port_count(m, lane, "input")
            free_in[(i.uid + UPK, lane)] = port_count(m, lane, "input", upkeep=True)
    plans = []
    for item in items:
        lane = item_lane(item)
        uk = upkeep_key(item)
        prod = [(i.uid, i.net[item]) for i in insts if i.net.get(item, 0) > 0]
        cons = ([(i.uid, -i.net[item]) for i in insts if i.net.get(item, 0) < 0]
                + [(i.uid + UPK, -i.net[uk]) for i in insts if i.net.get(uk, 0) < 0])
        fo = {u: free_out[(u, lane)] for u, _ in prod}
        fi = {u: free_in[(u, lane)] for u, _ in cons}
        for u, _ in prod:
            if fo[u] == 0:
                raise LayoutError(f"{by[u].mid}에 {item}({lane}) 출력 포트가 없습니다")
        for u, _ in cons:
            if fi[u] == 0:
                raise LayoutError(f"{by[u.split(UPK)[0]].mid}에 {item}({lane}) 입력 포트가 없습니다")
        for src, dst, rate in plan_item(item, lane, prod, cons, fo, fi):
            if src != "ext":
                free_out[(src, lane)] -= 1
            if dst != "ext":
                free_in[(dst, lane)] -= 1
            up = dst.endswith(UPK)
            plans.append(Plan(f"{item}{len(plans) + 1}", item, lane, src, dst.split(UPK)[0], rate, upkeep=up))
    return plans


# ---------------------------------------------------------------------------
# 3. 놓기
# ---------------------------------------------------------------------------

def assign_stages(insts, plans, mode="asap"):
    by = {i.uid: i for i in insts}
    preds = {i.uid: set() for i in insts}
    for p in plans:
        if p.src != "ext" and p.dst != "ext":
            preds[p.dst].add(p.src)
    memo = {}

    def depth(u, seen=()):
        if u in memo:
            return memo[u]
        if u in seen:
            return 0
        d = 0 if not preds[u] else 1 + max(depth(v, seen + (u,)) for v in preds[u])
        memo[u] = d
        return d

    for u in by:
        by[u].stage = depth(u)
    if mode != "alap":
        return
    # 가능한 늦게(ALAP): 소비처 바로 위 단계로 내린다
    succs = {u: [p.dst for p in plans if p.src == u and p.dst != "ext"] for u in by}
    for u in sorted(by, key=lambda u: -by[u].stage):
        if succs[u]:
            by[u].stage = max(by[u].stage, min(by[v].stage for v in succs[u]) - 1)


def order_rows(insts, plans):
    """같은 단계 안의 순서: 위 단계(공급원)의 평균 위치 순으로 → 아래로 내려가며 교차를 줄인다.
    0단계는 아래 단계(소비처)의 평균 위치로 한 번 더 정렬."""
    rows: dict = {}
    for i in insts:
        rows.setdefault(i.stage, []).append(i)
    pos = {}
    for st in sorted(rows):
        for k, i in enumerate(rows[st]):
            pos[i.uid] = k / max(1, len(rows[st]) - 1)
    preds = {i.uid: [] for i in insts}
    succs = {i.uid: [] for i in insts}
    for p in plans:
        if p.src != "ext" and p.dst != "ext":
            preds[p.dst].append(p.src)
            succs[p.src].append(p.dst)
    for _ in range(3):
        for st in sorted(rows)[1:]:
            rows[st].sort(key=lambda i: sum(pos[u] for u in preds[i.uid]) / len(preds[i.uid]) if preds[i.uid] else pos[i.uid])
            for k, i in enumerate(rows[st]):
                pos[i.uid] = k / max(1, len(rows[st]) - 1)
        for st in sorted(rows, reverse=True)[1:]:
            rows[st].sort(key=lambda i: sum(pos[u] for u in succs[i.uid]) / len(succs[i.uid]) if succs[i.uid] else pos[i.uid])
            for k, i in enumerate(rows[st]):
                pos[i.uid] = k / max(1, len(rows[st]) - 1)
    return rows


def row_candidates(rows, n_max=40, seed=7):
    """단계별 순서 후보: 무게중심 순서 + 레시피 묶음 순서를 바꾼 것들(같은 레시피는 붙여 둔다)."""
    import random
    rng = random.Random(seed)
    base = {st: list(r) for st, r in rows.items()}
    cands = [base]

    def grouped(row, order=None):
        groups = {}
        for i in row:
            groups.setdefault(i.recipe, []).append(i)
        keys = list(groups)
        if order is not None:
            keys = order(keys)
        return [i for k in keys for i in groups[k]]

    cands.append({st: grouped(r) for st, r in base.items()})
    seen = set()
    for _ in range(n_max * 3):
        if len(cands) >= n_max:
            break
        c = {st: grouped(r, lambda ks: rng.sample(ks, len(ks))) for st, r in base.items()}
        if rng.random() < 0.5:
            st = rng.choice(list(c))
            c[st] = list(reversed(c[st]))
        key = tuple((st, tuple(i.uid for i in r)) for st, r in sorted(c.items()))
        if key in seen:
            continue
        seen.add(key)
        cands.append(c)
    return cands


def place_rows(rows, machines, gx, gy, top, side):
    y = top
    width = 0
    for st in sorted(rows):
        row = rows[st]
        x = side
        hmax = 0
        for i in row:
            m = machines[i.mid]
            i.rot = best_rot(m)
            w, h = (m["h"], m["w"]) if i.rot % 180 else (m["w"], m["h"])
            i.x, i.y = x, y
            x += w + gx
            hmax = max(hmax, h)
        width = max(width, x - gx + side)
        y += hmax + gy
    return width, y - gy


# ---------------------------------------------------------------------------
# 4. 경로
# ---------------------------------------------------------------------------

class Router:
    def __init__(self, W, H, blocked, pipe_over=(), x0=0, y0=0, belt_under=(), belt_box=None):
        self.W, self.H = W, H
        self.belt_under = set(belt_under)  # 벨트만 지날 수 있는 막힌 칸(파이프 컨트롤 포트: 다리 없음)
        self.belt_box = belt_box           # 벨트가 갈 수 있는 사각형 (x0, y0, x1, y1): 거점 부지(테두리 제외)
        self.x0, self.y0 = x0, y0         # 격자 왼쪽 위(거점 테두리를 쓰면 음수)
        self.blocked = set(blocked)
        self.pipe_over = set(pipe_over)   # 파이프만 지날 수 있는 막힌 칸(벨트 물류 설비)
        self.reserved_lane: dict = {}     # 칸 → 예약한 포트의 종류(다른 종류 줄은 지나갈 수 있음)
        self.cells: dict = {}      # 칸 → [(plan, index)]
        self.reserved: dict = {}   # 칸 → plan id (끝점 예약)
        self.hist: dict = {}       # 칸 → 경합 이력 가산(되풀이 충돌 회피)

    @property
    def bridges(self):
        return {c for c in self.cells if self.bridge_lane(c)}

    def bridge_lane(self, c):
        """칸 c 에 같은 종류 두 줄이 지나면(브릿지 칸) 그 종류."""
        for lane in ("belt", "pipe"):
            if len(self.users(c, lane)) >= 2:
                return lane
        return None

    def users(self, c, lane):
        return [u for u in self.cells.get(c, []) if u[0].lane == lane]

    def others(self, c, lane):
        return [u for u in self.cells.get(c, []) if u[0].lane != lane]

    def inside(self, c):
        return self.x0 <= c[0] < self.x0 + self.W and self.y0 <= c[1] < self.y0 + self.H

    def held(self, c, plan):
        """다른 줄의 끝점 예약 칸인가(다른 종류 포트의 예약은 무시: 벨트와 파이프는 겹칠 수 있다)."""
        r = self.reserved.get(c)
        return r is not None and r != plan.id and self.reserved_lane.get(c, plan.lane) == plan.lane

    def is_blocked(self, c, plan):
        if plan.lane == "belt" and self.belt_box and not (self.belt_box[0] <= c[0] < self.belt_box[2]
                                                         and self.belt_box[1] <= c[1] < self.belt_box[3]):
            return True     # 벨트는 거점 부지 밖(테두리)으로 못 나간다
        return c in self.blocked and not ((plan.lane == "pipe" and c in self.pipe_over)
                                          or (plan.lane == "belt" and c in self.belt_under))

    def other_bridge(self, c, lane):
        """칸 c 가 지나갈 수 없는 다른 종류의 브릿지 칸인가. 파이프는 벨트 칸 어디든 지날 수 있고(브릿지 포함),
        벨트는 파이프 브릿지 칸을 지날 수 없다."""
        return lane == "belt" and len(self.others(c, lane)) >= 2

    def free_for(self, c, plan):
        if not self.inside(c) or self.is_blocked(c, plan) or self.held(c, plan):
            return False
        # 벨트와 파이프는 같은 칸에 겹칠 수 있다. 벨트는 파이프 브릿지 칸을 지나지 않는다.
        return not self.users(c, plan.lane) and not self.other_bridge(c, plan.lane)

    def crossable(self, c, d, plan):
        """칸 c 를 방향 d 로 곧게 지나며 기존 줄과 직각 교차(브릿지) 가능한가."""
        if not self.inside(c) or self.is_blocked(c, plan) or (c in self.reserved and self.reserved_lane.get(c, plan.lane) == plan.lane):
            return False
        users = self.users(c, plan.lane)
        if len(users) != 1:
            return False
        if plan.lane == "pipe" and self.others(c, plan.lane):   # 벨트는 파이프 브릿지 칸을 지날 수 없다
            return False
        other, k = users[0]
        if k == 0 or k == len(other.path) - 1:
            return False
        a, b = other.path[k - 1], other.path[k + 1]
        axis_other = "x" if a[1] == b[1] == c[1] else ("y" if a[0] == b[0] == c[0] else None)
        axis_mine = "x" if d in ("E", "W") else "y"
        return axis_other is not None and axis_other != axis_mine

    def route(self, plan, starts, goal_fn, hfun, max_expand=60000, soft=False):
        """starts: [(칸, 들어온 방향)] 중 하나에서 출발(여러 출발점을 한 번에 탐색).
        goal_fn(cell, heading) → 도착 가능 여부, hfun(cell) → 남은 거리 추정.
        soft=True: 다른 줄이 쓰는 칸도 (큰 비용을 치르고) 지나갈 수 있다 → 그 줄들을 뜯어내고 다시 놓는 데 쓴다."""
        openq, best, parent = [], {}, {}
        for start, h0 in starts:
            if self.free_for(start, plan) and best.get((start, h0), 1e18) > 0:
                best[(start, h0)] = 0.0
                heapq.heappush(openq, (hfun(start), 0.0, start, h0))
        n = 0
        while openq:
            f, g, c, h = heapq.heappop(openq)
            if g > best.get((c, h), 1e18):
                continue
            if goal_fn(c, h):
                path, bridges = [c], []
                key = (c, h)
                while key in parent:
                    key, via = parent[key]
                    if via:
                        path.append(via)
                        bridges.append(via)
                    path.append(key[0])
                return list(reversed(path)), bridges
            n += 1
            if n > max_expand:
                return None
            for d in FACES:
                if d == OPP[h]:
                    continue
                dx, dy = DIRS[d]
                nc = (c[0] + dx, c[1] + dy)
                step = 1.0 + (0.4 if d != h else 0.0)
                if self.free_for(nc, plan):
                    nk, ng, via, to = (nc, d), g + step + self.hist.get(nc, 0.0), None, nc
                elif self.crossable(nc, d, plan) and self.free_for((nc[0] + dx, nc[1] + dy), plan):
                    nc2 = (nc[0] + dx, nc[1] + dy)
                    nk, ng, via, to = (nc2, d), g + step + 7.0, nc, nc2
                elif soft and self.soft_ok(nc, plan):
                    nk, ng, via, to = (nc, d), g + step + 25.0 + 3 * self.hist.get(nc, 0.0), None, nc
                else:
                    continue
                if ng < best.get(nk, 1e18):
                    best[nk] = ng
                    parent[nk] = ((c, h), via)
                    heapq.heappush(openq, (ng + hfun(to), ng, to, d))
        return None

    def soft_ok(self, c, plan):
        if not self.inside(c) or self.is_blocked(c, plan):
            return False
        r = self.reserved.get(c)
        return r is None or r == plan.id

    def conflicts(self, plan, path, bridges):
        """path 가 지금 놓인 줄들과 부딪치는 줄 목록(정상 브릿지 교차는 제외)."""
        hit = []
        br = set(bridges)
        for c in path:
            if c in br:
                # 파이프 브릿지 칸을 지나는 벨트만 부딪침(파이프는 벨트 브릿지 위를 지날 수 있다)
                cand = self.others(c, plan.lane) if plan.lane == "pipe" else []
            else:
                cand = self.users(c, plan.lane)
                if self.other_bridge(c, plan.lane):        # 벨트가 파이프 브릿지 칸을 지남
                    cand = cand + self.others(c, plan.lane)
            for other, _ in cand:
                if other is not plan and other not in hit:
                    hit.append(other)
        return hit

    def commit(self, plan, path, bridges):
        plan.path = path
        for k, c in enumerate(path):
            self.cells.setdefault(c, []).append((plan, k))

    def remove(self, plan):
        for c in plan.path:
            us = [u for u in self.cells.get(c, []) if u[0] is not plan]
            if us:
                self.cells[c] = us
            else:
                self.cells.pop(c, None)
        plan.path = []


def _ports(inst, machines):
    p = place(inst.uid, machines[inst.mid], {"x": inst.x, "y": inst.y, "rot": inst.rot})
    return p


def route_all(insts, plans, machines, W, H, blocked, ext_faces=None, port_row=None, port_xmax=None):
    """ext_faces: 외부 공급·반출을 허용할 면 {"N","S","E","W"}(None 이면 네 면). 4번 협곡 거점은 창고 입출력 라인 쪽만.
    port_row: 거점 배치에서 창고 포트를 놓을 줄(y). 그 줄과 위쪽(창고 입출력 라인)은 벨트가 지나지 않고,
    창고와 오가는 벨트는 port_row + 1 칸에서 시작·끝난다(나중에 그 위에 창고 출력/입력 포트를 붙임). 포트끼리 3칸 이상 떨어짐."""
    by = {i.uid: i for i in insts}
    placed = {i.uid: _ports(i, machines) for i in insts}
    blocked = set(blocked)
    for p in placed.values():
        blocked |= p.cells
    strip = {(x, y) for x in range(W) for y in range(port_row + 1)} if port_row is not None else set()
    router = Router(W, H, blocked | strip, strip)
    used = set()
    # 포트 고르기: 상대 쪽에 가까운 포트부터
    def centre(uid):
        p = placed[uid]
        return (p.x + p.w / 2, p.y + p.h / 2)

    for pl in sorted(plans, key=lambda q: (q.src == "ext", q.dst == "ext")):
        for side, uid, want in (("src", pl.src, "output"), ("dst", pl.dst, "input")):
            if uid == "ext":
                continue
            other = pl.dst if side == "src" else pl.src
            oc = centre(other) if other != "ext" else (centre(uid)[0], -1 if side == "dst" else H)
            cands = [k for k, port in enumerate(placed[uid].ports)
                     if port["dir"] == want and port["lane"] == pl.lane and (uid, k) not in used
                     and (want == "output" or (port.get("group") == UPKEEP_GROUP) == pl.upkeep)]
            if not cands:
                raise LayoutError(f"{uid}: {pl.lane} {want} 포트 부족")
            k = min(cands, key=lambda k: abs(placed[uid].ports[k]["out_cell"][0] - oc[0])
                    + abs(placed[uid].ports[k]["out_cell"][1] - oc[1]))
            used.add((uid, k))
            setattr(pl, f"{side}_port", k)
            router.reserved[placed[uid].ports[k]["out_cell"]] = pl.id

    faces = set(ext_faces or ("N", "S", "E", "W"))
    border_in = ([((x, 0), "S") for x in range(W)] * ("N" in faces) + [((x, H - 1), "N") for x in range(W)] * ("S" in faces)
                 + [((0, y), "E") for y in range(H)] * ("W" in faces) + [((W - 1, y), "W") for y in range(H)] * ("E" in faces))

    def at_exit(c, h):  # 외부 반출: 허용된 가장자리에서 바깥을 보고 끝남
        return (("S" in faces and c[1] == H - 1 and h == "S") or ("N" in faces and c[1] == 0 and h == "N")
                or ("W" in faces and c[0] == 0 and h == "W") or ("E" in faces and c[0] == W - 1 and h == "E"))

    def to_border(c):
        return min(d for f, d in (("S", H - 1 - c[1]), ("N", c[1]), ("W", c[0]), ("E", W - 1 - c[0])) if f in faces)

    xmax = min(W - 2, port_xmax if port_xmax is not None else W - 2)

    def port_xs(pl):   # 이미 놓인 창고 포트 자리(x)
        xs = []
        for q in plans:
            if q is pl or q.lane != "belt" or not q.path:
                continue
            if q.src == "ext":
                xs.append(q.path[0][0])
            if q.dst == "ext":
                xs.append(q.path[-1][0])
        return xs

    def port_cells(pl):
        xs = port_xs(pl)
        return [x for x in range(1, xmax + 1) if all(abs(x - u) >= 3 for u in xs)]

    def endpoints(pl):
        if port_row is not None and pl.lane == "belt" and "ext" in (pl.src, pl.dst):
            y = port_row + 1
            ok = set(port_cells(pl))
            if pl.src == "ext":
                port = placed[pl.dst].ports[pl.dst_port]
                end, exit_h = port["out_cell"], OPP[port["face"]]
                goal = lambda c, h, e=end, x=exit_h: c == e and h != OPP[x]
                hfun = lambda c, e=end: abs(c[0] - e[0]) + abs(c[1] - e[1])
                starts = sorted([((x, y), "S") for x in ok], key=lambda s: hfun(s[0]))[:24]
            else:
                port = placed[pl.src].ports[pl.src_port]
                starts = [(port["out_cell"], port["face"])]
                goal = lambda c, h: c[1] == y and h == "N" and c[0] in ok
                hfun = lambda c: abs(c[1] - y) + (0 if c[0] in ok else 1)
            return starts, goal, hfun
        if pl.src != "ext":
            port = placed[pl.src].ports[pl.src_port]
            starts = [(port["out_cell"], port["face"])]
        else:
            starts = None
        if pl.dst != "ext":
            port = placed[pl.dst].ports[pl.dst_port]
            end, exit_h = port["out_cell"], OPP[port["face"]]
            goal = lambda c, h, e=end, x=exit_h: c == e and h != OPP[x]
            hfun = lambda c, e=end: abs(c[0] - e[0]) + abs(c[1] - e[1])
            if starts is None:   # 외부 공급: 네 가장자리 중 가까운 칸들에서 출발
                starts = sorted(border_in, key=lambda s: hfun(s[0]))[:24]
        else:
            goal, hfun = at_exit, to_border
        return starts, goal, hfun

    order = sorted(plans, key=lambda q: _est_len(q, placed, H))
    queue = list(order)
    budget = 4 * len(plans)         # 뜯어내고 다시 놓기(rip-up and reroute) 횟수 상한(넘으면 이 후보는 버림)
    while queue:
        pl = queue.pop(0)
        starts, goal, hfun = endpoints(pl)
        res = router.route(pl, starts, goal, hfun, max_expand=20000)
        if res is not None:
            router.commit(pl, *res)
            continue
        budget -= 1
        res = router.route(pl, starts, goal, hfun, max_expand=40000, soft=True) if budget > 0 else None
        if res is None:
            left = [pl] + queue
            raise LayoutError(f"경로를 찾지 못한 줄 {len(left)}개: {', '.join(p.id for p in left[:5])}")
        path, bridges = res
        hit = router.conflicts(pl, path, bridges)
        # 뜯는 줄이 놓았던 브릿지를 지나는 줄도 같이 뜯어야 교차 칸이 깨지지 않는다
        for c in path:
            if router.users(c, pl.lane) and c not in bridges:
                router.hist[c] = router.hist.get(c, 0.0) + 1.0
        for other in hit:
            for c in other.path:
                for o2, _ in router.cells.get(c, []):
                    if (o2 is not other and o2 is not pl and o2 not in hit and o2.lane == other.lane
                            and c in router.bridges):
                        hit.append(o2)
        for other in hit:
            router.remove(other)
        router.commit(pl, path, bridges)
        queue.extend(hit)
    return placed, router


def _est_len(pl, placed, H):
    def c(uid, side):
        if uid == "ext":
            return None
        p = placed[uid]
        return (p.x + p.w / 2, p.y + p.h / 2)
    a, b = c(pl.src, "src"), c(pl.dst, "dst")
    if a and b:
        return abs(a[0] - b[0]) + abs(a[1] - b[1])
    return (a or b)[1] if (a or b) else 0


# ---------------------------------------------------------------------------
# 5. 전력 기둥
# ---------------------------------------------------------------------------

def place_poles(insts, placed, router, machines, recipes, W, H):
    need = []
    for i in insts:
        pw = max(machines[i.mid].get("power", 0) or 0, recipes[i.recipe].get("power") or 0)
        if pw > 0:
            need.append(placed[i.uid])
    if not need:
        return []
    occupied = set(router.blocked) | set(router.cells) | set(router.reserved)
    pole_m = machines[POLE]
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
    left = list(need)
    poles = []
    taken = set()
    while left:
        best = None
        for (x, y), cells, cov in cands:
            if cells & taken:
                continue
            hit = [p for p in left if p.cells & cov]
            if hit and (best is None or len(hit) > len(best[2])):
                best = ((x, y), cells, hit)
        if best is None:
            raise LayoutError("전력 기둥을 놓을 자리가 없습니다")
        poles.append({"x": best[0][0], "y": best[0][1]})
        taken |= best[1]
        left = [p for p in left if p not in best[2]]
    return poles


# ---------------------------------------------------------------------------
# 조립
# ---------------------------------------------------------------------------

def layout_unit(insts, plans, machines, recipes, region, gx, gy, area=None, n_candidates=None, time_cap=300.0,
                ext_faces=None, port_row=None, port_xmax=None, side=1):
    """단계 배정(ASAP/ALAP) × 단계 안 순서 후보를 실제로 배선해 보고 가장 나은 것을 고른다.
    비용 = 브릿지 6 + 벨트·파이프 칸 수 + 면적 0.05.
    후보 수는 줄 수에 따라 정한다(같은 입력이면 같은 결과). 큰 배치는 후보 하나에 몇 초씩 걸려 줄을 줄인다.
    time_cap 은 비정상적으로 오래 걸릴 때만 끊는 안전장치."""
    if n_candidates is None:
        n_candidates = max(6, min(40, 600 // max(1, len(plans))))
    # 거점: 창고 포트와 설비 사이에 3칸 이상(창고 출력 줄 직선 칸에 아이템 컨트롤 포트를 끼울 자리).
    # 간격을 넓혀 다시 시도할 때(gy 증가)는 이 틈도 같이 넓힌다
    top = 2 if port_row is None else port_row + max(4, gy)
    blocked = set()
    for b in (area or {}).get("blocked", []):
        blocked |= {(x, y) for x in range(b["x"], b["x"] + b.get("w", 1)) for y in range(b["y"], b["y"] + b.get("h", 1))}
    best, last_err = None, None
    for mode in ("asap", "alap"):
        t_mode = time.monotonic()
        assign_stages(insts, plans, mode)
        for rows in row_candidates(order_rows(insts, plans), n_candidates):
            if time.monotonic() - t_mode > time_cap / 2:
                break
            for p in plans:
                p.path, p.src_port, p.dst_port = [], None, None
            w, h = place_rows(rows, machines, gx, gy, top, side)
            W, H = max(w + side, 8), h + 3
            if area:
                if W > area["w"] or H > area["h"]:
                    last_err = LayoutError(f"영역 {area['w']}×{area['h']}에 들어가지 않습니다(필요 {W}×{H} 이상)")
                    continue
                W, H = area["w"], area["h"]
            try:
                placed, router = route_all(insts, plans, machines, W, H, blocked, ext_faces, port_row, port_xmax)
                poles = place_poles(insts, placed, router, machines, recipes, W, H)
            except LayoutError as e:
                last_err = e
                continue
            cost = 6 * len(router.bridges) + sum(len(p.path) for p in plans) + 0.05 * W * H
            if best is None or cost < best[0]:
                best = (cost, to_layout(insts, plans, poles, region, W, H, area, router))
    if best is None:
        raise last_err or LayoutError("배치 후보가 없습니다")
    return best[1]


def to_layout(insts, plans, poles, region, W, H, area, router):
    ms = [{"uid": i.uid, "id": i.mid, "x": i.x, "y": i.y, "rot": i.rot, "recipe": i.recipe} for i in insts]
    for k, c in enumerate(sorted(router.bridges)):
        lane = router.bridge_lane(c)
        ms.append({"uid": f"브릿지{k + 1}", "id": "log_connector" if lane == "belt" else "pipe_connector",
                   "x": c[0], "y": c[1], "rot": 0})
    belts, pipes = [], []
    for p in plans:
        d = {"id": p.id, "item": p.item, "path": [list(c) for c in p.path]}
        if p.src == "ext":
            d["from"], d["rate"] = "external", round(p.rate, 6)
        if p.dst == "ext":
            d["to"] = "external"
        (belts if p.lane == "belt" else pipes).append(d)
    out = {"region": region, "area": {"w": W, "h": H, "blocked": (area or {}).get("blocked", [])},
           "machines": ms, "belts": belts, "pipes": pipes, "poles": poles}
    return out


def replicate(unit: dict, g: int, max_w: int | None = None, one_row: bool = False) -> dict:
    """one_row: 모든 복제를 한 줄로(4번 협곡 거점은 외부 줄이 북쪽 경계에서만 시작·끝나므로)."""
    if g <= 1:
        return unit
    W, H = unit["area"]["w"], unit["area"]["h"]
    per_row = g if one_row else max(1, (max_w // W) if max_w else g)
    out = {k: v for k, v in unit.items() if k not in ("machines", "belts", "pipes", "poles", "area")}
    out.update({"machines": [], "belts": [], "pipes": [], "poles": []})
    for k in range(g):
        ox, oy = (k % per_row) * W, (k // per_row) * H
        tag = f"-{k + 1}"
        for m in unit["machines"]:
            out["machines"].append({**m, "uid": m["uid"] + tag, "x": m["x"] + ox, "y": m["y"] + oy})
        for kind in ("belts", "pipes"):
            for ln in unit[kind]:
                out[kind].append({**ln, "id": ln["id"] + tag, "path": [[x + ox, y + oy] for x, y in ln["path"]]})
        out["poles"] += [{"x": p["x"] + ox, "y": p["y"] + oy} for p in unit["poles"]]
    rows = math.ceil(g / per_row)
    out["area"] = {"w": W * min(g, per_row), "h": H * rows, "blocked": []}
    return out


def auto_layout(req: dict, data_dir: Path | None = None) -> tuple[dict, dict]:
    recipes_l, regions = D.load(data_dir)
    recipes = {r["id"]: r for r in recipes_l}
    machines = load_machines(data_dir)
    region = req.get("region", "")
    area = req.get("area")
    base, ext_faces = None, None
    if req.get("base"):   # 거점: 부지 크기가 영역 상한. 4번 협곡은 외부 줄을 창고 입출력 라인 쪽 경계로만
        base = next((b for b in D.load_bases(data_dir) if req["base"] in (b["id"], b.get("name_ko"), b.get("site_zh"), *b.get("aliases", []))), None)
        if base is None:
            raise LayoutError(f"data/bases.json 에 없는 거점: {req['base']}")
        region = region or base["region"]
        area = area or {"w": base["size"]["w"], "h": base["size"]["h"], "blocked": []}
        wl = base.get("warehouse_line") or {}
        if wl.get("placement") == "ring":
            ext_faces = set(wl.get("faces", []))
    insts, g = build_units(req, recipes, machines)
    if ext_faces and g > 1:
        ext_faces = {"N"} & ext_faces   # 한 줄로 복제하므로 북쪽만(서쪽은 첫 단위만 닿음)
    port_row = port_xmax = None
    side = 1
    reg = regions.get(region) or {}
    gas = {it for it, x in reg.get("extraction_ppm", {}).items() if "기체 수집기" in (x.get("machine") or "")}
    natural = gas | set(reg.get("unlimited", []))
    if base and any(it["item"] in natural for i in insts for it in recipes[i.recipe]["inputs"]):
        side = 4    # 자연채취 암관 출구(3×3)가 서쪽 끝 설비 옆에도 들어갈 자리
    if base:
        # 창고 포트 줄: 4번 협곡은 테두리 라인 바로 안쪽(y = 0), 무릉은 북쪽에 라인(핵심 장치 + 기초 장치, 높이 4)을 깔고 그 아래(y = 4)
        wl = base.get("warehouse_line") or {}
        if wl.get("placement") == "ring":
            port_row, ext_faces = 0, {"N"}
            port_xmax = max(c["x"] + c["w"] for c in wl.get("cells", []) if c["y"] < 0) - 2
        else:
            port_row = 4
            port_xmax = _bus_cover(base, machines) - 2
    last_err = None
    for gx, gy in ((2, 4), (3, 6), (4, 8), (5, 11), (6, 14)):
        for i in insts:
            i.x = i.y = 0
        try:
            plans = wiring(insts, machines)
            unit_area = None if (area and g > 1) else area
            unit = layout_unit(insts, plans, machines, recipes, region, gx, gy, unit_area, ext_faces=ext_faces,
                               port_row=port_row, port_xmax=port_xmax, side=side)
        except LayoutError as e:
            last_err = e
            continue
        if req.get("power"):
            unit["power"] = dict(req["power"])   # 단위 검증은 전체 공급 전력으로(전체 검증에서 다시 확인)
        res = validate_layout(unit, data_dir)
        if not res["ok"]:
            last_err = LayoutError("; ".join(f"[{e['code']}] {e['msg']}" for e in res["errors"][:3]))
            if {e["code"] for e in res["errors"]} <= NON_GEOMETRIC:
                break    # 간격을 넓혀도 바뀌지 않는 오류
            continue
        lay = replicate(unit, g, area["w"] if area else None, one_row=bool(ext_faces) or port_row is not None)
        if base:
            if lay["area"]["w"] > area["w"] or lay["area"]["h"] > area["h"]:
                last_err = LayoutError(f"복제한 배치({lay['area']['w']}×{lay['area']['h']})가 부지를 넘습니다")
                continue
            lay["base"] = base["id"]
            lay["area"] = {"w": area["w"], "h": area["h"], "blocked": area.get("blocked", [])}
            try:
                attach_warehouse(lay, base, machines, port_row, natural, gas)
            except LayoutError as e:
                last_err = e
                continue
        if req.get("name"):
            lay["name"] = req["name"]
        if req.get("power"):
            lay["power"] = dict(req["power"])
        res = validate_layout(lay, data_dir)
        if area and (lay["area"]["w"] > area["w"] or lay["area"]["h"] > area["h"]):
            last_err = LayoutError(f"복제한 배치({lay['area']['w']}×{lay['area']['h']})가 영역을 넘습니다")
            continue
        if res["ok"]:
            if area:
                lay["area"] = {"w": area["w"], "h": area["h"], "blocked": area.get("blocked", [])}
                res = validate_layout(lay, data_dir)
            info = {"unit_copies": g, "gap": (gx, gy), "machines": len(lay["machines"]),
                    "belts": len(lay["belts"]), "pipes": len(lay["pipes"]), "poles": len(lay["poles"]),
                    "warnings": [w["msg"] for w in res["warnings"]], "ok": res["ok"]}
            return lay, info
        last_err = LayoutError("; ".join(f"[{e['code']}] {e['msg']}" for e in res["errors"][:3]))
    raise LayoutError(f"배치 실패: {last_err}")


def _bus_cover(base, machines) -> int:
    """무릉 초안의 창고 입출력 라인이 덮는 폭: 핵심 장치(4) + 기초 장치(8) × 개수(부지 폭과 상한 안)."""
    W = base["size"]["w"]
    src_w = machines[BUS_SRC]["w"]
    seg_len = machines[BUS_SEG]["h"]
    n = min((base.get("warehouse_line") or {}).get("max_sections", 99), (W - src_w) // seg_len)
    return src_w + seg_len * n


def _occupied(lay: dict, machines: dict, skip=None, fronts: bool = True) -> set:
    """설비·줄·기둥이 차지한 칸. fronts면 포트 앞 칸(줄을 꽂을 자리)도 막는다."""
    occ = set()
    for m in lay["machines"]:
        p = place(m["uid"], machines[m["id"]], m)
        occ |= p.cells
        if fronts:
            occ |= {tuple(port["out_cell"]) for port in p.ports}
    for kind in ("belts", "pipes"):
        for ln in lay.get(kind, []):
            if ln is not skip:
                occ |= {tuple(c) for c in ln["path"]}
    for pole in lay.get("poles", []):
        occ |= {(pole["x"] + i, pole["y"] + j) for i in range(2) for j in range(2)}
    return occ


NAT_OUT, NAT_SPLIT, NAT_ADM = "udpipe_unloader_1", "pipe_splitter", "pipe_admission"


def attach_natural(lay: dict, machines: dict, port_row: int, natural: set, gas: set = frozenset(),
                   veins: dict | None = None) -> None:
    """자연채취 자원의 외부 파이프를 부지 안 암관 출구(짝 없음)로 바꾼다.
    출구는 최소로: 같은 품목 파이프를 120 PPM 안으로 묶고(액체는 설비 4대까지) 묶음마다 출구 1개.
    묶음은 출구 → 분류기 사슬 → 컨트롤 포트(통과 속도 = 그 설비 몫) → 설비로 나눈다(마지막 설비는 나머지 전부).
    분류기는 막힌 줄의 남는 몫을 나머지 줄로 보내므로(검증기의 물 채우기) 각 설비가 정확히 제 몫을 받는다.
    묶음 배선에 실패하면 그 묶음만 줄마다 출구 1개로 되돌린다.
    veins(거점 natural_gas: 고농도·저농도 지점 수)가 있으면 기체 합계가 지점 합을 넘을 때 실패로 알리고,
    묶음마다 출구가 흘리려는 양(그 묶음 이상으로 모은 지점 합)을 구해 그보다 적으면 모든 갈래를 컨트롤 포트로 막는다."""
    from . import helpers as Hp
    v = Hp._validator(lay)
    dst = {ln["id"]: ln.get("dst") for ln in v.lines}
    cand = [ln for ln in lay.get("pipes", []) if ln.get("from") == "external" and ln["item"] in natural]
    n = [0]
    by_item: dict = {}
    for ln in cand:
        by_item.setdefault(ln["item"], []).append(ln)
    for item, lns in by_item.items():
        cap_n = 99 if item in gas else 4
        pts = (veins or {}).get(item) if (item in gas and veins is not None) else None
        if item in gas and veins is not None:
            hi, lo = int((pts or {}).get("high", 0)), int((pts or {}).get("low", 0))
            tot = sum(float(x.get("rate", PIPE_PPM)) for x in lns)
            if tot > V.GAS_HIGH_PPM * hi + V.GAS_LOW_PPM * lo + 1e-9:
                raise LayoutError(f"{item}: 거점 채취 지점(고농도 {hi}곳, 저농도 {lo}곳 = "
                                  f"{V.GAS_HIGH_PPM * hi + V.GAS_LOW_PPM * lo:g} PPM)보다 많이 씁니다(합계 {tot:g} PPM)")
        bins: list = []
        for ln in sorted(lns, key=lambda x: (-float(x.get("rate", PIPE_PPM)), x["id"])):
            r = float(ln.get("rate", PIPE_PPM))
            for b in bins:
                if b["ppm"] + r <= PIPE_PPM + 1e-9 and len(b["lines"]) < cap_n:
                    b["lines"].append(ln)
                    b["ppm"] += r
                    break
            else:
                bins.append({"lines": [ln], "ppm": r})
        if pts is not None:
            for b in bins:
                sup = V.gas_supply(b["ppm"], hi, lo)
                b["cap"] = min(sup, PIPE_PPM) if sup is not None else PIPE_PPM
        bins = [b for b in bins if b["lines"]]
        for b in bins:
            # 파이프는 최대 유량으로 흘리려 하므로 묶음 최대보다 적게 쓰면 마지막 갈래도 컨트롤 포트로 막는다
            b["limit"] = b["ppm"] < b.get("cap", PIPE_PPM) - 1e-9
            ok = (len(b["lines"]) > 1 or b["limit"]) and all(isinstance(dst.get(ln["id"]), tuple) for ln in b["lines"])
            if ok:
                done = False
                # 놓는 방식 여러 가지를 해 보고 파이프 칸 + 6×브릿지 + 감싸는 면적이 가장 적은 것을 쓴다
                snap, best = _snap(lay), None
                for open_area, by_x in ((0, True), (0, False), (1, True), (1, False), (2, True), (2, False)):
                    k0 = n[0]
                    try:
                        _natural_chain(lay, machines, port_row, item, b, dst, n, Hp, open_area, by_x)
                        cells = _occupied(lay, machines, fronts=False)
                        xs, ys = [c[0] for c in cells], [c[1] for c in cells]
                        cost = (sum(len(x["path"]) for x in lay["pipes"])
                                + 6 * sum(1 for m in lay["machines"] if m["id"] in BRIDGES)
                                + (max(xs) - min(xs) + 1) * (max(ys) - min(ys) + 1))
                        if best is None or cost < best[0]:
                            best = (cost, _snap(lay), n[0])
                    except (LayoutError, Hp.HelperError):
                        pass
                    _restore(lay, snap)
                    n[0] = k0
                if best is not None:
                    _restore(lay, best[1])
                    n[0] = best[2]
                    continue
            for ln in b["lines"]:
                ln = next(x for x in lay["pipes"] if x["id"] == ln["id"])
                _natural_one(lay, machines, port_row, ln, n)
                r = float(ln.get("rate", PIPE_PPM))
                cap = PIPE_PPM
                if item in gas and veins is not None:
                    sup = V.gas_supply(r, hi, lo)
                    cap = min(sup, PIPE_PPM) if sup is not None else PIPE_PPM
                if r < cap - 1e-9:      # 출구가 더 흘리려 하면 줄에 컨트롤 포트를 끼운다
                    insert_admission(lay, machines, ln, r, NAT_ADM, f"자연조절{n[0]}")


def _free_spots(lay, machines, mid, target, port_row, need_free=1, avoid=frozenset(), limit=20):
    """target 칸 가까이, 부지 안(y ≥ port_row)에서 설비 mid 를 놓을 자리 후보(가까운 순 limit 개).
    입력 포트 앞 칸과 출력 포트 앞 칸 need_free 개가 비어야 한다."""
    m = machines[mid]
    W, H = lay["area"]["w"], lay["area"]["h"]
    occ = _occupied(lay, machines) | set(avoid)
    found = []
    R = 14
    for rot in (0, 90, 180, 270):
        p0 = place("o", m, {"x": 0, "y": 0, "rot": rot})
        for dx in range(-R, R + 1):
            for dy in range(-R, R + 1):
                x, y = target[0] + dx - m["w"] // 2, target[1] + dy - m["h"] // 2
                p = place("o", m, {"x": x, "y": y, "rot": rot})
                if any(not (0 <= c[0] < W and port_row <= c[1] < H) for c in p.cells) or p.cells & occ:
                    continue
                fronts = [tuple(q["out_cell"]) for q in p.ports]
                if any(f in occ or not (0 <= f[0] < W and port_row <= f[1] < H) for f in fronts[:1] if p.ports[0]["dir"] == "input"):
                    continue
                outs = [tuple(q["out_cell"]) for q in p.ports if q["dir"] == "output"]
                if sum(1 for f in outs if f not in occ and 0 <= f[0] < W and port_row <= f[1] < H) < need_free:
                    continue
                cx, cy = x + p.w / 2, y + p.h / 2
                d = abs(cx - target[0]) + abs(cy - target[1])
                found.append((d, x, y, rot))
    found.sort()
    return [{"x": x, "y": y, "rot": rot} for _, x, y, rot in found[:limit]]


def _snap(lay):
    return json.loads(json.dumps(lay, ensure_ascii=False))


def _restore(lay, snap):
    """되돌리기: 부르는 쪽이 쥔 목록(lay["machines"] 등)은 그대로 두고 내용만 바꾼다."""
    for k in list(lay):
        if k not in snap:
            del lay[k]
    for k, v in snap.items():
        if isinstance(v, list) and isinstance(lay.get(k), list):
            lay[k][:] = v
        else:
            lay[k] = v


SPLIT_KIT = {"pipe": ("pipe_splitter", "pipe_admission"), "belt": ("log_splitter", "log_admission")}


def build_split(lay, machines, src, item, ends, port_row, names, Hp, total=None, limit_last=False, lane="pipe",
                y_min=None):
    """src 포트('uid:k')에서 ends 로 나눈다: src → (분류기 → 컨트롤 포트 → 설비) × (k-1) → 마지막 설비.
    ends: [{"id": 줄 id, "end": "uid:k", "cell": 부품을 놓을 기준 칸, "rate": 몫 PPM 또는 None(나머지)}], 나머지는 맨 뒤.
    limit_last 면 마지막 갈래도 컨트롤 포트로 막는다(보내는 쪽이 최대보다 적게 흘릴 때).
    컨트롤 포트는 먼저 분류기 → 설비 줄을 깔고 그 줄의 받는 쪽 끝 가까운 직선 칸에 끼운다(줄 중간 어디든,
    앞뒤 끝이면 보기 좋음). 끼울 칸이 없으면 컨트롤 포트를 따로 놓고 잇는다.
    부품은 가까운 자리 후보를 차례로 놓아 보고 실제로 줄이 (영역 안으로) 이어지는 첫 자리를 쓴다(앞 부품은 되짚지 않음)."""
    split_id, adm_id = SPLIT_KIT[lane]
    kind = "pipes" if lane == "pipe" else "belts"
    s_pre, a_pre = names
    W, H = lay["area"]["w"], lay["area"]["h"]
    y0 = port_row if y_min is None else y_min

    def inside(c):
        return 0 <= c[0] < W and y0 <= c[1] < H

    def link(src_, dst_, lid, rate=None):
        res = Hp.route(lay, src_, dst_, lane)
        if not all(inside(c) for c in res["path"] + res["bridges"]):
            raise Hp.HelperError("영역 밖으로 도는 길")
        Hp.add_route(lay, res, item, lid)
        if rate is not None:
            lay[kind][-1]["rate"] = rate
        return lay[kind][-1]

    def outputs(uid):
        v = Hp._validator(lay)
        p = v.placed[uid]
        used = {(ln["src"][0].uid, ln["src"][1]) for ln in v.lines if isinstance(ln.get("src"), tuple)}
        return [k for k, q in enumerate(p.ports) if q["dir"] == "output" and (uid, k) not in used]

    def attempt(spots, body):
        for spot in spots:
            snap = _snap(lay)
            try:
                return body(spot)
            except (LayoutError, Hp.HelperError):
                _restore(lay, snap)
        raise LayoutError(f"{item}: 분배 배선 실패")

    def limited(src_, e, a_uid, rate):
        """src_ → (컨트롤 포트 rate) → e["end"]. 줄에 끼우기 먼저, 안 되면 따로 놓기."""
        snap = _snap(lay)
        try:
            ln = link(src_, e["end"], e["id"], rate)
            insert_admission(lay, machines, ln, e["rate"], adm_id, a_uid)
            return
        except (LayoutError, Hp.HelperError):
            _restore(lay, snap)

        def put(sp):
            lay["machines"].append({"uid": a_uid, "id": adm_id, "rate": e["rate"], **sp})
            link(src_, f"{a_uid}:0", f"{e['id']}~in", rate)
            link(f"{a_uid}:1", e["end"], e["id"])
        attempt(_free_spots(lay, machines, adm_id, e["cell"], port_row, limit=30), put)

    prev = src
    for i, e in enumerate(ends):
        rate = total if i == 0 else None
        a_uid = f"{a_pre}-{i + 1}"
        if i == len(ends) - 1:
            if limit_last and e.get("rate"):
                limited(prev, e, a_uid, rate)
            else:
                link(prev, e["end"], e["id"], rate)
            break
        s_uid = f"{s_pre}-{i + 1}"
        nxt = ends[i + 1]["cell"]

        def put_split(sp, s_uid=s_uid, prev=prev, rate=rate, i=i):
            lay["machines"].append({"uid": s_uid, "id": split_id, **sp})
            link(prev, f"{s_uid}:0", f"{item}분배-{s_uid}", rate)
        attempt(_free_spots(lay, machines, split_id, e["cell"], port_row, need_free=2, limit=30), put_split)

        def dist(k, c, s_uid=s_uid):
            spl = Hp._validator(lay).placed[s_uid]
            return abs(spl.ports[k]["out_cell"][0] - c[0]) + abs(spl.ports[k]["out_cell"][1] - c[1])
        ks = outputs(s_uid)
        keep = min(ks, key=lambda k: dist(k, nxt))     # 다음 분류기 쪽 출력은 이어가기용으로 남긴다
        done = False
        for k in sorted((k for k in ks if k != keep), key=lambda k: dist(k, e["cell"])):
            snap = _snap(lay)
            try:
                limited(f"{s_uid}:{k}", e, a_uid, None)
                done = True
                break
            except (LayoutError, Hp.HelperError):
                _restore(lay, snap)
        if not done:
            raise LayoutError(f"{item}: 분류기 {s_uid}에서 {e['end']}로 이을 수 없음")
        free = outputs(s_uid)
        if not free:
            raise LayoutError("분류기 남은 출력 없음")
        prev = f"{s_uid}:{min(free, key=lambda k: dist(k, nxt))}"


def _natural_chain(lay, machines, port_row, item, b, dst, n, Hp, open_area=False, by_x=True):
    """묶음 하나: 출구를 받는 설비들 가운데 놓고 build_split 으로 나눈다.
    open_area: 설비 사이가 좁을 때, 부품을 설비 묶음 아래 빈 땅에 한 줄로 모아 놓고 긴 파이프로 잇는다."""
    members = sorted(b["lines"], key=lambda ln: (float(ln.get("rate", PIPE_PPM)), ln["id"]))
    ends = []
    for ln in members:
        q, k = dst[ln["id"]]
        ends.append({"id": ln["id"], "end": f"{q.uid}:{k}", "cell": tuple(q.ports[k]["out_cell"]),
                     "rate": float(ln.get("rate", PIPE_PPM))})
    ids = {ln["id"] for ln in members}
    lay["pipes"] = [x for x in lay["pipes"] if x["id"] not in ids]
    cx = round(sum(e["cell"][0] for e in ends) / len(ends))
    cy = round(sum(e["cell"][1] for e in ends) / len(ends))
    # 받는 설비를 x 순으로 훑어 줄이 덜 엇갈리게(마지막 갈래가 나머지를 받으면 가장 큰 몫을 맨 뒤로)
    if by_x:
        last = [] if b.get("limit") else [ends.pop()]
        ends = sorted(ends, key=lambda e: e["cell"]) + last
    if open_area:      # 1: 받는 설비 x 아래 한 줄, 2: 가운데에서 오른쪽으로 4칸 간격
        cy = max(c[1] for c in _occupied(lay, machines)) + 4
        for i, e in enumerate(ends):
            e["cell"] = (e["cell"][0], cy) if open_area == 1 else (cx + 4 * (i + 1), cy)
    tag = f"{n[0] + 1}"
    out_uid = f"자연채취{tag}"
    spots = _free_spots(lay, machines, NAT_OUT, (cx, cy), port_row, limit=1)
    if not spots:
        raise LayoutError(f"{item}: 자연채취 출구 자리 없음")
    lay["machines"].append({"uid": out_uid, "id": NAT_OUT, **spots[0]})
    build_split(lay, machines, f"{out_uid}:0", item, ends, port_row, (f"자연분배{tag}", f"자연조절{tag}"), Hp,
                total=b["ppm"], limit_last=bool(b.get("limit")))
    n[0] += 1


def _natural_one(lay: dict, machines: dict, port_row: int, ln: dict, n: list) -> None:
    """파이프 하나에 출구 하나: 출구의 출력 포트 바깥 칸이 줄 위의 칸이 되도록, 받는 설비에 가장 가까운 빈 자리를 고르고 앞쪽 줄은 지운다."""
    mid = NAT_OUT
    m = machines[mid]
    W, H = lay["area"]["w"], lay["area"]["h"]
    occ = _occupied(lay, machines, skip=ln)
    path = [tuple(c) for c in ln["path"]]
    for k in range(len(path) - 1, -1, -1):
        rest = set(path[k:])
        for rot in (0, 90, 180, 270):
            p0 = place("o", m, {"x": 0, "y": 0, "rot": rot})
            ox, oy = p0.ports[0]["out_cell"]
            x, y = path[k][0] - ox, path[k][1] - oy
            p = place("o", m, {"x": x, "y": y, "rot": rot})
            if any(not (0 <= c[0] < W and port_row <= c[1] < H) for c in p.cells) or p.cells & (occ | rest):
                continue
            n[0] += 1
            lay["machines"].append({"uid": f"자연채취{n[0]}", "id": mid, "x": x, "y": y, "rot": rot})
            ln["path"] = [list(c) for c in path[k:]]
            ln.pop("from")
            return
    for o in (occ, _occupied(lay, machines, skip=ln, fronts=False)):
        if _natural_detour(lay, m, mid, o, path, port_row, W, H, n[0] + 1, ln):
            n[0] += 1
            return
    raise LayoutError(f"{ln['id']}: 자연채취 암관 출구를 놓을 빈 자리가 없습니다")


def _natural_detour(lay, m, mid, occ, path, port_row, W, H, n, ln) -> bool:
    """줄 위에 출구를 붙일 수 없으면, 받는 칸 가까운 빈 자리에 출구를 놓고 새 파이프 길을 찾는다(BFS)."""
    goal = path[-1]
    cands = []
    for rot in (0, 90, 180, 270):
        p0 = place("o", m, {"x": 0, "y": 0, "rot": rot})
        ox, oy = p0.ports[0]["out_cell"]
        for x in range(-ox - 3, W):
            for y in range(port_row, H):
                out = (x + ox, y + oy)
                d = abs(out[0] - goal[0]) + abs(out[1] - goal[1])
                if d <= 24:
                    cands.append((d, x, y, rot))
    cands.sort()
    for _, x, y, rot in cands[:400]:
        p = place("o", m, {"x": x, "y": y, "rot": rot})
        if any(not (0 <= c[0] < W and port_row <= c[1] < H) for c in p.cells) or p.cells & occ:
            continue
        start = tuple(p.ports[0]["out_cell"])
        block = (occ | p.cells) - {goal}
        if start in block or not (0 <= start[0] < W and port_row <= start[1] < H):
            continue
        prev = {start: None}
        q = [start]
        while q and goal not in prev:
            nq = []
            for c in q:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nc = (c[0] + dx, c[1] + dy)
                    if nc in prev or nc in block or not (0 <= nc[0] < W and port_row <= nc[1] < H):
                        continue
                    prev[nc] = c
                    nq.append(nc)
            q = nq
        if goal not in prev:
            continue
        route = []
        c = goal
        while c is not None:
            route.append(list(c))
            c = prev[c]
        lay["machines"].append({"uid": f"자연채취{n}", "id": mid, "x": x, "y": y, "rot": rot})
        ln["path"] = route[::-1]
        ln.pop("from")
        return True
    return False


def insert_admission(lay: dict, machines: dict, ln: dict, rate: float, mid: str, uid: str, near: str = "end") -> None:
    """줄 ln 의 직선 칸 하나에 컨트롤 포트(mid)를 끼우고 줄을 앞뒤 둘로 나눈다(컨트롤 포트는 줄 중간
    직선 구간 어디든, 앞뒤 끝이면 보기 좋음). 받는 쪽 끝에 가까운 칸부터 본다. 둘째 줄 id 는 '<id>~'."""
    path = [tuple(c) for c in ln["path"]]
    m = machines[mid]
    occ = _occupied(lay, machines, skip=ln, fronts=False)
    kind = "belts" if m["ports"][0]["lane"] == "belt" else "pipes"
    same = set()
    for x in lay.get(kind, []):
        if x is not ln:
            same |= {tuple(c) for c in x["path"]}
    order = range(len(path) - 2, 0, -1) if near == "end" else range(1, len(path) - 1)
    for i in order:
        a, c, b = path[i - 1], path[i], path[i + 1]
        # 끼울 칸과 그 앞뒤 칸은 다른 줄·설비(브릿지 포함)가 없는 칸이어야 줄 끝이 컨트롤 포트에 바로 닿는다
        # 브릿지 칸 바로 옆이면 줄 끝이 브릿지 포트로 읽히므로 앞뒤 두 칸까지 비어 있어야 한다
        near = set(path[max(0, i - 2): i + 3])
        if (a[0] - c[0], a[1] - c[1]) != (c[0] - b[0], c[1] - b[1]) or near & (occ | same):
            continue
        for rot in (0, 90, 180, 270):
            p = place("o", m, {"x": c[0], "y": c[1], "rot": rot})
            ins = [q for q in p.ports if q["dir"] == "input"]
            outs = [q for q in p.ports if q["dir"] == "output"]
            if tuple(ins[0]["out_cell"]) == a and tuple(outs[0]["out_cell"]) == b:
                lay["machines"].append({"uid": uid, "id": mid, "x": c[0], "y": c[1], "rot": rot, "rate": rate})
                tail = {k: v for k, v in ln.items() if k not in ("id", "path", "from", "rate")}
                tail.update(id=f"{ln['id']}~", path=[list(x) for x in path[i + 1:]])
                for k in ("to",):
                    ln.pop(k, None)
                ln["path"] = [list(x) for x in path[:i]]
                lay[kind].append(tail)
                return
    raise LayoutError(f"{ln['id']}: 컨트롤 포트를 끼울 직선 칸이 없습니다")


def _limit_wh_line(lay, machines, port_row, ln, rate, uid):
    """창고 출력 줄에 아이템 컨트롤 포트: 줄의 직선 칸(받는 쪽 끝 → 보내는 쪽 끝 순)에 끼우고,
    끼울 칸이 없으면 줄을 지우고 포트 → 컨트롤 포트 → 설비로 다시 깐다(build_split 한 갈래)."""
    for near in ("end", "start"):
        try:
            return insert_admission(lay, machines, ln, rate, "log_admission", uid, near=near)
        except LayoutError:
            pass
    from . import helpers as Hp
    v = Hp._validator(lay)
    vl = next(x for x in v.lines if x["id"] == ln["id"])
    src, dst = vl.get("src"), vl.get("dst")
    if not (isinstance(src, tuple) and isinstance(dst, tuple)):
        raise LayoutError(f"{ln['id']}: 컨트롤 포트를 끼울 직선 칸이 없습니다")
    q, k = dst
    lay["belts"] = [x for x in lay["belts"] if x is not ln]
    build_split(lay, machines, f"{src[0].uid}:{src[1]}", ln["item"],
                [{"id": ln["id"], "end": f"{q.uid}:{k}", "cell": tuple(q.ports[k]["out_cell"]), "rate": rate}],
                port_row, (f"{uid}분배", uid), Hp, limit_last=True, lane="belt")


def attach_warehouse(lay: dict, base: dict, machines: dict, port_row: int, natural: set = frozenset(),
                     gas: set = frozenset()) -> None:
    """초안의 외부 벨트를 창고 포트로 바꾸고(무릉은 라인도 깔고), 자연채취 파이프를 암관 출구로 바꾸고, 코어를 빈 자리에 놓는다."""
    ms = lay["machines"]
    xs = []
    n_in = n_out = 0
    wh_out_lines = []
    for ln in lay["belts"]:
        if ln.get("from") == "external":
            wh_out_lines.append(ln)
            x, y = ln["path"][0]
            n_out += 1
            ms.append({"uid": f"창고출력{n_out}", "id": WH_OUT, "x": x - 1, "y": port_row, "rot": 0})
            ln.pop("from")
            xs.append(x)
        if ln.get("to") == "external":
            x, y = ln["path"][-1]
            n_in += 1
            ms.append({"uid": f"창고입력{n_in}", "id": WH_IN, "x": x - 1, "y": port_row, "rot": 180})
            ln.pop("to")
            xs.append(x)
    wl = base.get("warehouse_line") or {}
    if wl.get("placement") != "ring" and xs:
        src_w = machines[BUS_SRC]["w"]
        seg_len = machines[BUS_SEG]["h"]
        ms.append({"uid": "창고핵심", "id": BUS_SRC, "x": 0, "y": 0, "rot": 0})
        need = max(xs) + 2
        k = 0
        while src_w + seg_len * k < need:
            ms.append({"uid": f"창고기초{k + 1}", "id": BUS_SEG, "x": src_w + seg_len * k, "y": 0, "rot": 90})
            k += 1
        if k > wl.get("max_sections", 99) or src_w + seg_len * k > lay["area"]["w"]:
            raise LayoutError("창고 입출력 라인이 부지 폭이나 기초 장치 상한을 넘습니다")
    if natural and base.get("region") == "무릉":
        attach_natural(lay, machines, port_row, natural, gas, base.get("natural_gas"))
    # 창고 출력 포트는 벨트 최대(30)로 흘리려 하므로 적게 꺼내는 줄은 아이템 컨트롤 포트로 막는다
    for k, ln in enumerate(wh_out_lines):
        r = float(ln.get("rate", BELT_PPM))
        ln.pop("rate", None)        # 출력 포트는 양을 정할 수 없다(늘 30). 꺼낼 양은 컨트롤 포트의 rate
        if r < BELT_PPM - 1e-9:
            _limit_wh_line(lay, machines, port_row, ln, r, f"창고조절{k + 1}")
    # 코어(9×9): 부지 안 빈 자리(오른쪽 아래부터)
    core = base.get("core")
    if not core:
        return
    occ = _occupied(lay, machines)
    cw, ch = machines[core]["w"], machines[core]["h"]
    W, H = lay["area"]["w"], lay["area"]["h"]
    for y in range(H - ch, port_row, -1):
        for x in range(W - cw, -1, -1):
            cells = {(x + i, y + j) for i in range(-1, cw + 1) for j in range(-1, ch + 1)}   # 한 칸 여유
            if not cells & occ:
                ms.append({"uid": "코어", "id": core, "x": x, "y": y, "rot": 0})
                return
    raise LayoutError("코어(9×9)를 놓을 빈 자리가 없습니다")


NON_GEOMETRIC = {"전력 부족", "처리량 초과", "품목 불일치", "미연결 입력", "미연결 출력", "열에너지 뱅크"}
LAYOUT_SKIP = {"열에너지 뱅크", "정수 노드"}   # 1차 범위 밖(영역·뱅크·정수 노드)


def request_from_rates(res: dict, region: str) -> tuple[dict, list]:
    """rates --json 결과 → 배치 요청. 정수 대수가 있는 제작 레시피만. 반환: (요청, 뺀 항목)."""
    ms, skipped = [], []
    for s in res["stages"]:
        if s.get("unit") != "대" or not s.get("count_int") or ":" not in s["id"]:
            skipped.append(s["id"])
            continue
        if s.get("machine") in LAYOUT_SKIP or s.get("env"):
            skipped.append(s["id"])
            continue
        ms.append({"recipe": s["id"], "count": int(s["count_int"]),
                   "util": round(float(s["count"]) / int(s["count_int"]), 6)})
    req = {"region": region, "machines": ms}
    extra = float(res.get("power_generated") or 0) - float(res.get("power_base") or 0)
    if extra > 1e-6:
        # 열에너지 뱅크(배치 밖)가 내는 전력: 이 배치가 만드는 배터리를 태운다고 보고 외부 공급 전력으로 넣는다
        req["power"] = {"extra": round(extra, 3), "note": "열에너지 뱅크(배치 밖) 발전분"}
    return req, skipped


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="efcli draft", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("request", type=Path, help="배치 요청 JSON 또는 rates --json 결과(--from-rates)")
    ap.add_argument("-o", "--out", type=Path)
    ap.add_argument("--from-rates", action="store_true")
    ap.add_argument("--region")
    a = ap.parse_args(argv)
    req = json.loads(a.request.read_text(encoding="utf-8"))
    if a.from_rates:
        req, skipped = request_from_rates(req, a.region or req.get("region", ""))
        if skipped:
            print(f"배치에서 뺀 항목(1차 범위 밖): {', '.join(skipped)}")
    if a.region:
        req["region"] = a.region
    try:
        lay, info = auto_layout(req)
    except LayoutError as e:
        print(f"배치 실패: {e}", file=sys.stderr)
        return 1
    out = a.out or a.request.with_name(a.request.stem + ".layout.json")
    out.write_text(json.dumps(lay, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"배치 → {out}: 설비 {info['machines']}, 벨트 {info['belts']}, 파이프 {info['pipes']}, 기둥 {info['poles']}, "
          f"단위 복제 {info['unit_copies']}, 영역 {lay['area']['w']}×{lay['area']['h']}, 검증 {'통과' if info['ok'] else '실패'}")
    for w in info["warnings"]:
        print(f"  - 경고: {w}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
