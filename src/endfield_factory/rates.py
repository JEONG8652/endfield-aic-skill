"""비율 계산기: 목표 PPM → 설비 대수, 단계별 유량, 벨트/파이프 줄 수, 전력, 지역 채취 상한.

모델(선형계획):
  변수   공정(레시피)마다 설비 대수 n ≥ 0 (연속). 채취 원자재마다 사용량 s ≥ 0.
  제약   모든 아이템의 생산 − 소모 + 채취 = 목표량 (부산물도 0 으로 맞춘다: 처리 안 된 부산물은 설비를 멈춘다)
         s ≤ 지역 채취 상한 (액체류는 상한 없음), 천화로 ≤ 16대, 정수 노드 ≤ 1개(무릉성 바깥 고정 시설, 부지 공간 없음)
  목표   (a) -t 만 주면: 목표량을 맞추는 원자재 사용량 최소화
         (b) -m 을 주면: 가용 원자재(지역 상한·외부 공급) 안에서 최대화 품목의 가중합을 최대로 한다.
             -t 는 하한(최소 생산량)이 된다. 중간재는 등식 수지라 쌓이거나 모자라지 않는다.
             남은 원자재와 병목(전부 사용한 원자재)을 함께 보고한다.

원본 규칙 반영:
  * 회당 수량·시간 → 설비 1대 PPM. 확률 출력은 기댓값.
  * 전환기 상시 소모(6 PPM)는 설비 1대당 투입으로 더한다.
  * 안정 환경 정제기 분리 필터 반감은 '@안정' 변형 공정으로 둔다. 안정/산성 환경 공정을 쓰면
    기체 분산기 1곳(비활성 기체 / 산성 기체 6 PPM)을 고정 수요로 더한다.
  * 명/회/형 변환은 '영역 1개'를 가상 설비로 둔다(영역 처리량·식양 기체 소모는 ENV_AREA).
  * 정수화: 설비 대수를 올림한 뒤 상시 소모·영역 기체를 정수 기준으로 다시 계산하고, 그 차이를
    추가 수요로 넣어 다시 푼다(최대 6회). 지역 상한 검사는 정수 기준 값으로 한다.
  * 투입 대기 사이클: n 대를 ⌈n⌉ 대로 나누어 돌리면 각 설비 가동률 u = n/⌈n⌉,
    실효 사이클 = 레시피 시간 / u (원본 Notes '투입 대기' 예와 같은 계산).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass, field

from . import data as D
from . import lp

EPS = 1e-7
MAX_INT_ROUNDS = 12

# 명/회/형 영역 1개(4중첩) 기본값. 원본 Notes '명회로 environment rules'.
#   명·회: 4중첩 직선 벨트 = 변환율 100%, 5×5 영역에 벨트 5줄 × 30 = 150 PPM
#   형: 레벨 2(명2+회2) 직선 + 루프백, c = 0.8 → 벨트당 신규 투입 F ≤ 30·0.8 = 24, 5줄 = 120 PPM
#   기체: 일반 명회로 4대 × 6 = 24 PPM / 분화 명회로 사용 시 층당 3 PPM → 12 PPM
ENV_AREA = {
    "ming": {"name": "명 영역(4중첩)", "cap": 150.0},
    "hui": {"name": "회 영역(4중첩)", "cap": 150.0},
    "heng": {"name": "형 영역(레벨2, 루프백)", "cap": 120.0},
}
ENV_GAS = "식양 기체"
ENV_GAS_PER_AREA = {"regular": 24.0, "split": 12.0}
DISPERSER_GAS = {"stable": "비활성 기체", "acid": "산성 기체"}
DISPERSER_PPM = 6.0
BASE_POWER = 200.0  # 원본: 열에너지 뱅크 없이 기본 발전량
BANK_BURN_S = 40.0  # 원본: 열에너지 뱅크 1개는 배터리 1개를 40초 동안 태운다(동시에 1개만)
POWER = "@전력"      # 전력 수지용 가상 아이템. 저장(최대 100,000)으로 간헐 운전을 평균하므로 연속값으로 둔다.


@dataclass
class Proc:
    id: str
    machine: str
    region: str
    ins: dict           # 설비 1대(또는 단위)당 분당 투입
    outs: dict          # 설비 1대당 분당 산출
    power: float = 0.0
    time_s: float | None = None
    env: str | None = None
    unit: str = "대"     # '대' | 'PPM'(영역 변환) | '영역'
    upkeep: dict = field(default_factory=dict)  # 정수 대수 기준으로 다시 셀 상시 소모(분당/대)
    source: str = ""
    max_count: float | None = None
    group: str | None = None  # 대수 상한을 함께 받는 설비 묶음


def _ppm(qty, time_s):
    return qty * 60.0 / time_s


def build_procs(recipes: list[dict], region: str, split_forge: bool = True, power_balance: bool = True) -> list[Proc]:
    allowed = {region} | ({"4번 협곡"} if region == "무릉" else set())
    procs: list[Proc] = []
    machine_limit = {}
    for r in recipes:
        ml = r.get("rules", {}).get("machine_limit")
        if ml:
            machine_limit[ml["machine"]] = ml["max"]
    for r in recipes:
        if r["region"] not in allowed:
            continue
        if r["kind"] == "craft":
            t = r["time_s"]
            ins: dict = {}
            for i in r["inputs"]:
                ins[i["item"]] = ins.get(i["item"], 0.0) + _ppm(i["qty"], t)
            outs: dict = {}
            for o in r["outputs"]:
                q = o["qty"] * o.get("prob", 1.0)
                outs[o["item"]] = outs.get(o["item"], 0.0) + _ppm(q, t)
            upkeep = {u["item"]: u["ppm"] for u in r.get("rules", {}).get("upkeep", [])}
            for k, v in upkeep.items():
                ins[k] = ins.get(k, 0.0) + v
            src = f"L{r['source_line']}" + (" (역방향 자동 생성)" if r.get("derived") else "")
            p = Proc(r["id"], r["machine"], r["region"], ins, outs, r.get("power", 0.0), t, r.get("env"),
                     upkeep=upkeep, source=src)
            if r["machine"] in machine_limit:
                p.group, p.max_count = r["machine"], machine_limit[r["machine"]]
            procs.append(p)
            for eff in r.get("rules", {}).get("env_effects", []):
                v_ins = dict(ins)
                v_ins[eff["item"]] = v_ins[eff["item"]] * eff["qty_factor"]
                procs.append(Proc(r["id"] + "@안정", r["machine"], r["region"], v_ins, dict(outs), p.power, t,
                                  eff["env"], upkeep=upkeep, source=src + " 안정 환경 변형"))
        elif r["kind"] == "env_conversion":
            mode = r["env_area"]
            i, o = r["inputs"][0], r["outputs"][0]
            procs.append(Proc(r["id"], r["machine"], r["region"], {i["item"]: 1.0, f"@{mode}": 1.0},
                              {o["item"]: 1.0}, unit="PPM", source=f"L{r['source_line']}"))
        elif r["kind"] == "special" and r["machine"] == "정수 노드":
            # 입력 파이프 3개 × 120 = 오염수 360 PPM, 30:1 → 양정 폐액 12 PPM. 1개만 설치 가능.
            procs.append(Proc(r["id"], "정수 노드", r["region"], {"오염수": 360.0}, {"양정 폐액": 12.0},
                              source=f"L{r['source_line']}", max_count=1.0, group="정수 노드"))
    for r in recipes:
        fp = r.get("rules", {}).get("fuel_power")
        if fp and r["region"] in allowed:
            bat = r["outputs"][0]["item"]
            procs.append(Proc(f"열에너지 뱅크:{bat}", "열에너지 뱅크", r["region"], {bat: 60.0 / BANK_BURN_S},
                              {POWER: float(fp)}, time_s=BANK_BURN_S, source=f"L{r['source_line']} 전력발전량 {fp}"))
    if power_balance:
        for p in procs:
            if p.power:
                p.ins[POWER] = p.ins.get(POWER, 0.0) + p.power
    if region == "무릉":
        gas = ENV_GAS_PER_AREA["split" if split_forge else "regular"]
        for mode, a in ENV_AREA.items():
            procs.append(Proc(f"영역:{mode}", a["name"], "무릉", {ENV_GAS: gas}, {f"@{mode}": a["cap"]},
                              unit="영역", upkeep={ENV_GAS: gas},
                              source="Notes 명회로 규칙" + (" (분화 명회로)" if split_forge else "")))
    return procs


def raw_supply(recipes, regions, region):
    """채취 가능한 원자재: item → {limit (None=무제한), machine, rate, power}."""
    reg = regions.get(region, {})
    limits = reg.get("extraction_ppm", {})
    unlimited = set(reg.get("unlimited", []))
    out = {}
    for r in recipes:
        if r["kind"] != "extract" or r["region"] != region:
            continue
        if "수동으로 옮겨야" in r.get("notes", ""):
            continue  # 휴대용 채굴기: 자동 이송이 아니므로 라인 계산에서 제외
        item = r["outputs"][0]["item"]
        rate = _ppm(r["outputs"][0]["qty"], r["time_s"])
        cand = {"machine": r["machine"], "rate": rate, "power": r.get("power", 0.0)}
        if item in unlimited:
            limit = None
        else:
            limit = limits.get(item, {}).get("ppm", 0.0)
        prev = out.get(item)
        if prev is None or cand["power"] < prev["power"]:
            out[item] = {"limit": limit, **cand}
    return out


def _relevant(procs, targets, supply):
    by_out, by_in = {}, {}
    for p in procs:
        for k in p.outs:
            by_out.setdefault(k, []).append(p)
        for k in p.ins:
            by_in.setdefault(k, []).append(p)
    chosen: dict[str, Proc] = {}
    need = list(targets)
    seen_items = set()
    while need:
        it = need.pop()
        if it in seen_items:
            continue
        seen_items.add(it)
        for p in by_out.get(it, []):
            if p.id in chosen:
                continue
            chosen[p.id] = p
            need.extend(p.ins)
            for o in p.outs:  # 부산물은 처리처(소모 공정)도 후보로
                if o not in seen_items:
                    need.append(o)
                    for q in by_in.get(o, []):
                        if q.id not in chosen and not q.outs.keys() & {o}:
                            chosen[q.id] = q
                            need.extend(q.ins)
                            need.extend(q.outs)
    return list(chosen.values())


def solve(recipes, regions, region, targets: dict, maximize: dict | None = None,
          supply_extra: dict | None = None, split_forge=True, forbid=(), use_scipy=True,
          power_balance: bool = True) -> dict:
    procs = [p for p in build_procs(recipes, region, split_forge, power_balance)
             if not any(f and (f == p.id or f == p.machine) for f in forbid)]
    supply = raw_supply(recipes, regions, region)
    if power_balance:
        supply[POWER] = {"limit": BASE_POWER, "machine": "기본 발전", "rate": None, "power": 0.0}
    for k, v in (supply_extra or {}).items():
        supply[k] = {"limit": v, "machine": "외부 공급", "rate": None, "power": 0.0}
    maximize = maximize or {}
    fixed: dict = {}   # 정수화·환경 조성으로 생긴 추가 수요
    history = []
    converged = False
    for it in range(MAX_INT_ROUNDS):
        demand = dict(targets)
        for k, v in fixed.items():
            demand[k] = demand.get(k, 0.0) + v
        res = _solve_once(procs, supply, demand, maximize, use_scipy, power_balance)
        if res["status"] != "optimal":
            res["iterations"] = history
            return res
        new_fixed = _integer_extras(res, supply, power_balance)
        history.append({k: round(v, 4) for k, v in new_fixed.items()})
        if all(new_fixed.get(k, 0) <= fixed.get(k, 0) + 1e-6 for k in new_fixed):
            converged = True
            break
        # 단조 증가(키별 최댓값)로만 갱신한다: 올림 대수가 진동해도 수렴하고, 추가 수요는 항상 충분하다.
        fixed = {k: max(fixed.get(k, 0.0), new_fixed.get(k, 0.0)) for k in set(fixed) | set(new_fixed)}
    res["fixed_extra"] = fixed   # 마지막으로 푼 LP 에 실제로 넣은 추가 수요
    res["integer_converged"] = converged
    res["iterations"] = history
    res.update(_report(res, supply, region, targets, fixed))
    return res


def _solve_once(procs, supply, demand, maximize, use_scipy, power_balance=True):
    cand = _relevant(procs, list(demand) + list(maximize) + ([POWER] if power_balance else []), supply)
    items = set(demand) | set(maximize)
    for p in cand:
        items |= set(p.ins) | set(p.outs)
    items = sorted(items)
    sup_items = [i for i in items if i in supply]
    max_items = [i for i in items if i in maximize]
    surplus = [POWER] if POWER in items else []  # 남는 전력은 저장·버림
    nP, nS, nM = len(cand), len(sup_items), len(max_items)
    n = nP + nS + nM + len(surplus)
    idx = {it: k for k, it in enumerate(items)}
    A_eq = [[0.0] * n for _ in items]
    b_eq = [demand.get(it, 0.0) for it in items]
    for j, p in enumerate(cand):
        for k, v in p.outs.items():
            A_eq[idx[k]][j] += v
        for k, v in p.ins.items():
            A_eq[idx[k]][j] -= v
    for j, it in enumerate(sup_items):
        A_eq[idx[it]][nP + j] = 1.0
        s = supply[it]
        if POWER in idx and s.get("rate") and s.get("power"):
            A_eq[idx[POWER]][nP + j] -= s["power"] / s["rate"]  # 채굴기 전력(1 PPM당)
    for j, it in enumerate(surplus):
        A_eq[idx[it]][nP + nS + nM + j] = -1.0
    for j, it in enumerate(max_items):
        A_eq[idx[it]][nP + nS + j] = -1.0
    A_ub, b_ub = [], []
    for j, it in enumerate(sup_items):
        lim = supply[it]["limit"]
        if lim is not None:
            row = [0.0] * n
            row[nP + j] = 1.0
            A_ub.append(row)
            b_ub.append(lim)
    groups = {}
    for j, p in enumerate(cand):
        if p.group:
            groups.setdefault(p.group, (p.max_count, []))[1].append(j)
    for g, (mx, cols) in groups.items():
        row = [0.0] * n
        for j in cols:
            row[j] = 1.0
        A_ub.append(row)
        b_ub.append(mx)
    # 목표 함수
    c = [0.0] * n
    # 최대화일 때 설비·원자재 비용은 동률 해소용으로만 아주 작게 둔다(최대화 가중치를 침범하지 않게).
    w_mach = 0.01 if maximize else 1.0
    for j, p in enumerate(cand):
        c[j] = w_mach * (0.0001 if p.unit == "PPM" else 0.01 + 0.0001 * p.power)
    w_raw = 0.00001 if maximize else 1.0
    for j, it in enumerate(sup_items):
        c[nP + j] = 0.0 if it == POWER else w_raw * (0.01 if D.phase(it) == "liquid" else 1.0)
    for j, it in enumerate(max_items):
        c[nP + nS + j] = -maximize[it]
    r = lp.solve(c, A_eq, b_eq, A_ub, b_ub, use_scipy=use_scipy)
    if not r.ok:
        missing = [it for it in demand if it not in supply and not any(it in p.outs for p in cand)]
        return {"status": r.status, "message": r.message,
                "hint": f"생산 경로가 없는 품목: {missing}" if missing else "지역 상한·설비 상한 안에서 수지를 맞출 수 없음"}
    x = r.x
    run = [(p, x[j]) for j, p in enumerate(cand) if x[j] > EPS]
    used = {it: x[nP + j] for j, it in enumerate(sup_items) if x[nP + j] > EPS}
    extra = {it: x[nP + nS + j] for j, it in enumerate(max_items)}
    return {"status": "optimal", "run": run, "raw": used, "maximized": extra, "lp_vars": n, "lp_rows": len(items)}


def _integer_extras(res, supply, power_balance=True) -> dict:
    """정수 대수로 올림했을 때 늘어나는 상시 소모, 환경 조성 기체, 전력."""
    extra: dict = {}
    envs = set()
    for p, n in res["run"]:
        k = math.ceil(n - 1e-6)
        if p.upkeep:
            for item, per in p.upkeep.items():
                extra[item] = extra.get(item, 0.0) + (k - n) * per
        if power_balance and p.power and p.unit == "대":
            extra[POWER] = extra.get(POWER, 0.0) + (k - n) * p.power
        if p.env:
            envs.add(p.env)
    if power_balance:
        for it, used in res["raw"].items():
            s = supply[it]
            if s.get("rate") and s.get("power"):
                k = math.ceil(used / s["rate"] - 1e-9)
                extra[POWER] = extra.get(POWER, 0.0) + (k - used / s["rate"]) * s["power"]
    for e in envs:
        g = DISPERSER_GAS[e]
        extra[g] = extra.get(g, 0.0) + DISPERSER_PPM
    return {k: v for k, v in extra.items() if v > 1e-9}


def effective_cycle(time_s: float, n: float) -> tuple[int, float, float]:
    """연속 대수 n 을 ⌈n⌉ 대로 나눠 돌릴 때 (정수 대수, 가동률, 실효 사이클 초)."""
    k = max(1, math.ceil(n - 1e-6))
    u = n / k
    return k, u, (time_s / u if u > 0 else math.inf)


def input_limited_cycle(time_s: float, per_cycle: dict, supply_pps: dict) -> float:
    """투입 대기 사이클(원본 Notes): 공급이 느리면 1회분 재료가 모일 때까지 기다린다.

    실효 사이클 = max(레시피 시간, 재료마다 (회당 소모 ÷ 초당 공급)).
    예) 2초 레시피, 재료 2개, 재료가 2초에 1개 공급 → max(2, 2 / 0.5) = 4초 → 산출 1개/4초.
    """
    waits = [q / supply_pps[k] if supply_pps.get(k, 0) > 0 else math.inf for k, q in per_cycle.items()]
    return max([time_s] + waits)


def _report(res, supply, region, targets, fixed) -> dict:
    stages = []
    power = 0.0
    item_flow: dict = {}
    for p, n in sorted(res["run"], key=lambda t: (t[0].unit != "대", t[0].machine, t[0].id)):
        st = {"id": p.id, "machine": p.machine, "source": p.source, "unit": p.unit, "count": n}
        if p.unit == "PPM":
            st["count_int"] = None
        else:
            k = max(1, math.ceil(n - 1e-6))
            st["count_int"] = k
            if p.time_s:
                _, u, eff = effective_cycle(p.time_s, n)
                st["utilization"] = u
                st["cycle_s"] = p.time_s
                st["effective_cycle_s"] = eff
            power += k * p.power
        st["power"] = (st["count_int"] or 0) * p.power
        st["inputs"] = {k: v * n for k, v in p.ins.items() if not k.startswith("@")}
        if p.outs.get(POWER):
            st["power_out"] = p.outs[POWER] * n
        st["outputs"] = {k: v * n for k, v in p.outs.items() if not k.startswith("@")}
        st["lanes"] = {k: math.ceil(v / D.lane_capacity(k) - 1e-9)
                       for k, v in {**st["inputs"], **st["outputs"]}.items() if v > EPS}
        st["env"] = p.env
        for k, v in st["outputs"].items():
            item_flow.setdefault(k, [0.0, 0.0])[0] += v
        for k, v in st["inputs"].items():
            item_flow.setdefault(k, [0.0, 0.0])[1] += v
        stages.append(st)
    raw = []
    # 사용하지 않은 원자재도 상한이 있으면 '남음'으로 보인다(가용 원자재를 다 썼는지 확인용).
    raw_items = set(res["raw"]) | {k for k, s in supply.items() if s["limit"]}
    for it in sorted(raw_items):
        if it == POWER:
            continue
        used = res["raw"].get(it, 0.0)
        s = supply[it]
        lim = s["limit"]
        miners = math.ceil(used / s["rate"] - 1e-9) if s["rate"] else None
        mpower = (miners or 0) * s["power"]
        power += mpower
        if lim is None:
            status = "상한 없음"
        elif used > lim + 1e-6:
            status = "초과"
        elif used >= lim - 1e-6:
            status = "전부 사용"
        else:
            status = "남음"
        raw.append({"item": it, "used": used, "limit": lim, "machine": s["machine"], "machines": miners,
                    "power": mpower, "left": None if lim is None else max(0.0, lim - used), "status": status})
    envs = sorted({st["env"] for st in stages if st["env"]})
    violations = [f"{r['item']} {r['used']:.2f}/{r['limit']:g} PPM 초과" for r in raw if r["status"] == "초과"]
    gen = BASE_POWER + sum(st.get("power_out", 0.0) for st in stages)
    return {"region": region, "targets": targets, "stages": stages, "raw_usage": raw, "power": power,
            "power_generated": gen,
            "power_base": BASE_POWER, "env_zones": envs, "violations": violations,
            "item_flow": {k: {"produced": a, "consumed": b} for k, (a, b) in sorted(item_flow.items())}}


# ---------------------------------------------------------------------------
# 출력
# ---------------------------------------------------------------------------

def fmt(v, nd=2):
    return f"{v:.{nd}f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)


def render_text(res: dict) -> str:
    if res["status"] != "optimal":
        return f"풀이 실패({res['status']}): {res.get('hint', '')}\n"
    L = [f"# 비율 계산 — {res['region']}", ""]
    if res.get("maximized"):
        L.append("최대화 결과: " + ", ".join(f"{k} +{fmt(v)} PPM" for k, v in res["maximized"].items()))
    L.append("목표: " + (", ".join(f"{k} {fmt(float(v))} PPM" for k, v in res["targets"].items()) or "-"))
    if res.get("fixed_extra"):
        L.append("정수화·환경 조성 추가 수요: " + ", ".join(
            (f"전력 {fmt(v)}" if k == POWER else f"{k} {fmt(v)} PPM") for k, v in res["fixed_extra"].items()))
    L += ["", "## 공정", "", "| 설비 | 레시피 | 대수(연속) | 대수 | 가동률 | 실효 사이클(초) | 투입 PPM | 산출 PPM | 줄 수 | 전력 |",
          "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for s in res["stages"]:
        if s["unit"] == "PPM":
            cnt, ci, u, eff = f"{fmt(s['count'])} PPM", "-", "-", "-"
        else:
            cnt, ci = fmt(s["count"], 3), f"{s['count_int']}{'' if s['unit'] == '대' else ' ' + s['unit']}"
            u = f"{s['utilization'] * 100:.0f}%" if "utilization" in s else "-"
            eff = fmt(s["effective_cycle_s"]) if "effective_cycle_s" in s else "-"
        ins = ", ".join(f"{k} {fmt(v)}" for k, v in s["inputs"].items())
        outs = ", ".join(f"{k} {fmt(v)}" for k, v in s["outputs"].items()) or "(처리)"
        lanes = ", ".join(f"{k} {v}" for k, v in s["lanes"].items())
        env = f" [{'안정' if s['env'] == 'stable' else '산성'} 환경]" if s["env"] else ""
        L.append(f"| {s['machine']}{env} | {s['id']} | {cnt} | {ci} | {u} | {eff} | {ins} | {outs} | {lanes} | {fmt(s['power'])} |")
    L += ["", "## 원자재·지역 채취 상한", "", "| 자원 | 사용 PPM | 상한 | 남은 PPM | 상태 | 채취 설비 | 대수 |",
          "| --- | --- | --- | --- | --- | --- | --- |"]
    for r in res["raw_usage"]:
        lim = "-" if r["limit"] is None else fmt(float(r["limit"]))
        left = "-" if r.get("left") is None else fmt(r["left"])
        L.append(f"| {r['item']} | {fmt(r['used'])} | {lim} | {left} | {r['status']} | {r['machine']} | {r['machines'] or '-'} |")
    if res.get("maximized"):
        full = [r["item"] for r in res["raw_usage"] if r["status"] == "전부 사용"]
        left = [f"{r['item']} {fmt(r['left'])}" for r in res["raw_usage"] if r["status"] == "남음" and r["used"] > EPS]
        L.append("")
        L.append("병목(전부 사용): " + (", ".join(full) or "없음 — 설비 상한·전력이 병목"))
        if left:
            L.append("남은 원자재(" + ", ".join(left) + " PPM)는 병목 자원 없이는 최대화 품목을 늘리는 데 쓸 수 없음")
    gen = res.get("power_generated", res["power_base"])
    L += ["", f"## 전력: 소비 {fmt(res['power'])} (정수 대수 기준) / 발전 {fmt(gen)} "
              f"(기본 {fmt(res['power_base'])} + 열에너지 뱅크 {fmt(gen - res['power_base'])}), "
              f"{'부족 ' + fmt(res['power'] - gen) if res['power'] > gen + 1e-6 else '충족'}"]
    for s in res["stages"]:
        if s.get("power_out"):
            L.append(f"- {s['id']}: 뱅크 {fmt(s['count'], 3)}개분(간헐 운전 포함), 배터리 "
                     + ", ".join(f"{k} {fmt(v)} PPM" for k, v in s['inputs'].items()) + f" → {fmt(s['power_out'])}")
    if res["env_zones"]:
        L.append("기체 분산기 환경 필요: " + ", ".join(
            f"{'안정' if e == 'stable' else '산성'}({DISPERSER_GAS[e]} {fmt(DISPERSER_PPM)} PPM)" for e in res["env_zones"]))
    L.append("")
    L.append("상한 위반: " + ("; ".join(res["violations"]) if res["violations"] else "없음"))
    L.append("")
    L.append("창고: 최종 생산품은 창고로 넣는다(창고 입력 포트·코어 입력 포트·프로토콜 저장함). 같은 지역의 거점은 창고를 "
             "공유하므로, 공정을 거점별로 나눠 중간품을 한 거점에서 창고에 넣고 다른 거점에서 꺼내 쓸 수 있다"
             "(--supply = 창고에서 꺼내 쓰는 양).")
    return "\n".join(L) + "\n"


def to_json(res: dict) -> str:
    out = {k: v for k, v in res.items() if k not in ("run",)}
    return json.dumps(out, ensure_ascii=False, indent=1, default=str)


def _parse_kv(values):
    out = {}
    for v in values or []:
        k, _, num = v.rpartition("=")
        if not k:
            raise SystemExit(f"'아이템=수치' 형식이 아님: {v}")
        out[k.strip()] = float(num)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="efcli rates", description="목표 PPM → 설비 대수·유량·전력·채취 상한")
    ap.add_argument("--region", default="무릉", choices=["무릉", "4번 협곡"])
    ap.add_argument("--target", "-t", action="append", help="'아이템=PPM' (여러 번)")
    ap.add_argument("--maximize", "-m", action="append", help="'아이템=가중치' 상한 안에서 최대화")
    ap.add_argument("--supply", action="append", help="'아이템=PPM' 외부 공급(채집품, 다른 거점이 창고에 넣은 중간품 등)")
    ap.add_argument("--forbid", action="append", default=[], help="쓰지 않을 레시피 id 또는 설비 이름")
    ap.add_argument("--no-split-forge", action="store_true",
                    help="분화 명회로를 배치할 수 없을 때: 일반 명회로(영역당 식양 기체 24 PPM)로 계산. 기본은 분화 명회로(12 PPM)")
    ap.add_argument("--no-power-balance", action="store_true", help="참고용: 전력을 수지에 넣지 않고 소비량만 보고(기본은 자급)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--no-scipy", action="store_true", help="scipy 가 있어도 내장 풀이기 사용")
    a = ap.parse_args(argv)
    recipes, regions = D.load()
    res = solve(recipes, regions, a.region, _parse_kv(a.target), _parse_kv(a.maximize), _parse_kv(a.supply),
                not a.no_split_forge, a.forbid, use_scipy=not a.no_scipy, power_balance=not a.no_power_balance)
    sys.stdout.write(to_json(res) if a.json else render_text(res))
    return 0 if res["status"] == "optimal" else 1


if __name__ == "__main__":
    raise SystemExit(main())
