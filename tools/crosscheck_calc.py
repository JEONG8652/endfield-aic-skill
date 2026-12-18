"""endfield-calc(jambochen/endfield-calc, MIT, 1.7) 레시피·채취 상한과 우리 데이터 대조 — 개발용 임시 도구.

명세 §5: endfield-calc 는 대조 보고만 한다. 데이터를 저장소에 복사하지 않는다.
이 도구는 스킬 패키지에 들어가지 않는다(build_skill.sh 가 복사하지 않음).

준비(저장소 밖에서)
  git clone --depth 1 https://github.com/jambochen/endfield-calc <EC>
  python tools/crosscheck_calc.py <EC> --tsx <tsx 실행 파일>     # 덤프까지 자동(EC 의 npm 설치 불필요)
  python tools/crosscheck_calc.py <EC> --dump <덤프 JSON>         # 미리 만든 덤프 사용

결과: docs/xcheck_endfield_calc.md (차이 목록만)
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from endfield_factory import data as D  # noqa: E402

DUMP_TS = """
import { recipes } from "@/data/recipes";
import { defaultRawCapsByDomain } from "@/data/raw-caps";
const caps: Record<string, Record<string, number>> = {};
for (const [d, m] of defaultRawCapsByDomain) caps[d] = Object.fromEntries(m);
process.stdout.write(JSON.stringify({ recipes, caps }));
"""

DOMAIN = {"domain_1": "4번 협곡", "domain_2": "무릉"}
GAS_ENV = {1: "stable", 3: "acid"}
# endfield-calc 한국어 설비 이름 → 원본 md 설비 이름(괄호 변형 제외 기준)
FAC_KO = {"폐기물 처리기": "오염수 처리기", "씨앗 추출기": "씨앗추출기",
          "액체 · 기체 전환기": "액체-기체 전환기", "고체 · 기체 전환기": "고체-기체 전환기"}
SKIP_FAC = {"magic_spawner_1", "magic_spawner_2"}  # 명회로 변환은 모델이 달라(영역·벨트) 따로 비교하지 않음


def norm(s: str) -> str:
    return re.sub(r"\s+", "", s)


def base_machine(m: str) -> str:
    return re.sub(r"\(.*?\)$", "", m).strip()


def key(machine, ins, outs):
    f = lambda xs: tuple(sorted((norm(i), round(q, 6)) for i, q in xs))  # noqa: E731
    return (norm(machine), f(ins), f(outs))


def run_dump(ec: Path, tsx: str) -> Path:
    tmp = ec / "src" / "__xcheck_dump.ts"
    tmp.write_text(DUMP_TS, encoding="utf-8")
    try:
        out = subprocess.run([tsx, "--tsconfig", "tsconfig.app.json", str(tmp.relative_to(ec))], cwd=ec,
                             capture_output=True, text=True, timeout=600)
    finally:
        tmp.unlink(missing_ok=True)
    if out.returncode != 0:
        sys.exit(f"덤프 실패:\n{out.stderr[-2000:]}")
    f = Path(tempfile.mkdtemp()) / "ec_dump.json"
    f.write_text(out.stdout, encoding="utf-8")
    return f


def load_ec(ec: Path, dump: Path):
    raw = json.loads(dump.read_text(encoding="utf-8"))
    loc = ec / "public" / "locales" / "ko"
    item_ko = json.loads((loc / "item.json").read_text(encoding="utf-8"))
    fac_ko = json.loads((loc / "facility.json").read_text(encoding="utf-8"))
    return raw, item_ko, fac_ko


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ec_repo", type=Path)
    ap.add_argument("--dump", type=Path, help="미리 만든 덤프 JSON")
    ap.add_argument("--tsx", help="tsx 실행 파일 경로(덤프 자동 실행)")
    ap.add_argument("--commit", default=None)
    ap.add_argument("-o", "--out", type=Path, default=ROOT / "docs" / "xcheck_endfield_calc.md")
    a = ap.parse_args(argv)
    if not a.dump:
        if not a.tsx:
            ap.error("--dump 또는 --tsx 가 필요합니다")
        a.dump = run_dump(a.ec_repo, a.tsx)
    if not a.commit:
        r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=a.ec_repo, capture_output=True, text=True)
        a.commit = r.stdout.strip() or None
    raw, item_ko, fac_ko = load_ec(a.ec_repo, a.dump)
    recipes, regions = D.load()

    # 우리 이름 ↔ 게임 아이템 id: IP 대조(docs/xcheck_ip_recipes.md '추정 이름 대응')로 얻은 id 를 쓴다.
    # IP 와 endfield-calc 는 같은 게임 id 를 쓰므로, 그 id 에 대응되는 우리 이름으로 바꿔 비교한다.
    ours_by_id = {}
    xf = ROOT / "docs" / "xcheck_ip_recipes.md"
    if xf.exists():
        for m in re.finditer(r"^\| ([^|]+?) \| `?([a-z0-9_]+)`? \|$", xf.read_text(encoding="utf-8"), re.M):
            ours_by_id[m.group(2)] = m.group(1)
    name_note = {}

    BOTTLE = {"copper": "item_copper_bottle", "copperenr": "item_copper_enr_bottle", "glass": "item_glass_bottle",
              "glassenr": "item_glass_enr_bottle", "iron": "item_iron_bottle", "ironenr": "item_iron_enr_bottle",
              "xiranenr": "item_activity_xiranite_enr_bottle"}

    def iname(i):
        # endfield-calc 한국어 이름표는 채운 병·캔을 빈 병 이름으로만 적는다 → id 로 '용기(내용물 담기 완료)'를 만든다
        m = re.match(r"item_fbottle_([a-z]+)_(.+)$", i)
        if m and m.group(1) in BOTTLE:
            liq = m.group(2)
            liq_id = f"item_liquid_plant_{liq}" if liq.startswith("grass_") else f"item_liquid_{liq}"
            return f"{iname(BOTTLE[m.group(1)])}({iname(liq_id)} 담기 완료)"
        m = re.match(r"item_gasjar_copper_(gas_.+)$", i)
        if m:
            return f"{iname('item_copper_jar')}({iname('item_' + m.group(1))} 담기 완료)"
        if i in ours_by_id:
            if item_ko.get(i) and norm(item_ko[i]) != norm(ours_by_id[i]):
                name_note[ours_by_id[i]] = item_ko[i]
            return ours_by_id[i]
        return item_ko.get(i, i)

    ec_items_ko = {norm(v) for v in item_ko.values()} | {norm(v) for v in ours_by_id.values()}
    ours = {}
    our_items = set()
    for r in recipes:
        if r["kind"] != "craft":
            continue
        m = base_machine(r["machine"])
        ins = [(i["item"], i["qty"]) for i in r["inputs"]]
        outs = [(o["item"], o["qty"] * o.get("prob", 1.0)) for o in r["outputs"]]
        our_items |= {i for i, _ in ins + outs}
        ours.setdefault(key(m, ins, outs), []).append(r)
    theirs = {}
    for r in raw["recipes"]:
        if r["facilityId"] in SKIP_FAC:
            continue
        m = fac_ko.get(r["facilityId"], r["facilityId"])
        m = FAC_KO.get(m, m)
        ins = [(iname(i["itemId"]), i["amount"]) for i in r["inputs"]]
        outs = [(iname(o["itemId"]), o["amount"]) for o in r["outputs"]]
        ec_items_ko.update(norm(n) for n, _ in ins + outs)  # id 로 만든 채운 병·캔 이름도 아는 이름으로
        theirs.setdefault(key(m, ins, outs), []).append(r)

    same, time_diff, env_diff = [], [], []
    for k in set(ours) & set(theirs):
        o, t = ours[k][0], theirs[k][0]
        if abs(o["time_s"] - t["craftingTime"]) > 1e-9:
            time_diff.append((o, t))
        oe = o.get("env")
        te = GAS_ENV.get(t.get("gasEnv"))
        if oe != te:
            env_diff.append((o, t, oe, te))
        same.append(k)
    only_ours = [ours[k][0] for k in set(ours) - set(theirs)]
    only_theirs = [theirs[k][0] for k in set(theirs) - set(ours)]

    # 같은 설비·같은 출력으로 짝을 지어 수량 차이를 찾는다
    def sig(k):
        return (k[0], tuple(n for n, _ in k[2]), tuple(n for n, _ in k[1]))
    ours_by_sig = {sig(k): ours[k][0] for k in set(ours) - set(theirs)}
    qty_diff = []
    for k in set(theirs) - set(ours):
        o = ours_by_sig.get(sig(k))
        if o:
            qty_diff.append((o, theirs[k][0], k))
    paired_o = {id(o) for o, _, _ in qty_diff}
    paired_t = {id(t) for _, t, _ in qty_diff}
    only_ours = [o for o in only_ours if id(o) not in paired_o]
    only_theirs = [t for t in only_theirs if id(t) not in paired_t]
    name_missing = sorted(i for i in our_items if norm(i) not in ec_items_ko)

    L = ["# endfield-calc 대조 보고 (개발용 임시, tools/crosscheck_calc.py)", "",
         f"endfield-calc 커밋 `{a.commit or '?'}` / 비교 대상: 우리 craft 레코드 {sum(len(v) for v in ours.values())}건, "
         f"endfield-calc 레시피 {sum(len(v) for v in theirs.values())}건(명회로 변환 제외)", "",
         f"- 완전 일치(설비·입출력·수량): {len(same)}건",
         f"- 시간 차이: {len(time_diff)}건", f"- 환경 조건 차이: {len(env_diff)}건",
         f"- 같은 설비·품목인데 수량 차이: {len(qty_diff)}건",
         f"- 우리에게만 있음: {len(only_ours)}건", f"- endfield-calc 에만 있음: {len(only_theirs)}건",
         f"- 우리 품목 이름 중 endfield-calc 한국어 이름에 없는 것: {len(name_missing)}개", ""]

    L += ["## 지역 채취 상한", "", "| 지역 | 자원 | 우리(원본 md) | endfield-calc |", "| --- | --- | --- | --- |"]
    for dom, caps in raw["caps"].items():
        reg = DOMAIN.get(dom, dom)
        lim = regions.get(reg, {}).get("extraction_ppm", {})
        for iid, v in caps.items():
            nm = iname(iid)
            ov = lim.get(nm, {}).get("ppm")
            mark = "" if ov == v else " **차이**"
            L.append(f"| {reg} | {nm} | {ov if ov is not None else '-'} | {v}{mark} |")

    def fmt_r(ins, outs):
        f = lambda xs: " + ".join(f"{n} {q:g}" for n, q in xs)  # noqa: E731
        return f"{f(ins)} → {f(outs)}"

    L += ["", "## 시간 차이", ""] + [f"- `{o['id']}` (원본 {o['source_line']}행): 우리 {o['time_s']:g}초 / endfield-calc {t['craftingTime']:g}초"
                                    for o, t in time_diff] + (["- 없음"] if not time_diff else [])
    L += ["", "## 환경 조건 차이", ""] + [f"- `{o['id']}`: 우리 {oe} / endfield-calc {te}" for o, t, oe, te in env_diff] \
        + (["- 없음"] if not env_diff else [])
    L += ["", "## 수량 차이(같은 설비·같은 품목)", ""]
    for o, t, k in sorted(qty_diff, key=lambda x: x[0]["id"]):
        L.append(f"- `{o['id']}` (원본 {o.get('source_line', '-')}행)\n  - 우리: "
                 f"{fmt_r([(i['item'], i['qty']) for i in o['inputs']], [(x['item'], x['qty']) for x in o['outputs']])}, {o['time_s']:g}초\n"
                 f"  - endfield-calc: {fmt_r(k[1], k[2])}, {t['craftingTime']:g}초")
    if not qty_diff:
        L.append("- 없음")
    L += ["", "## 우리에게만 있음", ""] + [f"- `{o['id']}` (원본 {o.get('source_line', '-')}행)" for o in sorted(only_ours, key=lambda o: o["id"])] \
        + (["- 없음"] if not only_ours else [])
    L += ["", "## endfield-calc 에만 있음", ""]
    for t in sorted(only_theirs, key=lambda t: t["id"]):
        m = fac_ko.get(t["facilityId"], t["facilityId"])
        L.append(f"- {m}: {fmt_r([(iname(i['itemId']), i['amount']) for i in t['inputs']], [(iname(o['itemId']), o['amount']) for o in t['outputs']])}, "
                 f"{t['craftingTime']:g}초 (`{t['id']}`)")
    if not only_theirs:
        L.append("- 없음")
    L += ["", "## 품목 이름(우리 이름이 endfield-calc 한국어 이름표에 없음)", "", ", ".join(name_missing) or "없음", ""]
    L += ["## 같은 게임 id, 다른 한국어 이름(참고: 우리 / endfield-calc)", ""] + \
        [f"- {k} / {v}" for k, v in sorted(name_note.items())] + [""]
    a.out.write_text("\n".join(L), encoding="utf-8")
    print(f"일치 {len(same)} / 시간 {len(time_diff)} / 환경 {len(env_diff)} / 수량 {len(qty_diff)} / "
          f"우리만 {len(only_ours)} / 상대만 {len(only_theirs)} / 이름 {len(name_missing)} → {a.out}")


if __name__ == "__main__":
    main()
