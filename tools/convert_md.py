#!/usr/bin/env python3
"""레시피 원본 md → data/*.json 변환기 (표준 라이브러리만 사용).

원본(진실의 근원):
  source/endfieldrecipies.md          게임 1.7 레시피·설비·물류 표
  source/muleung_extraction_limits.md 지역별 채취 상한 표

출력:
  data/recipes.json   표의 모든 데이터 행(1행 = 1레코드). kind 로 구분
  data/regions.json   지역별 채취 상한
  docs/convert_report.md  변환 검증 보고(누락·수치 불일치·해석 플래그)

원칙:
  * 원본 문자열은 레코드의 raw 에 그대로 남긴다. 해석한 값과 raw 를 다시 대조한다.
  * 원본끼리 또는 원본과 계산값이 어긋나면 고치지 않고 보고서에 올린다.
  * 이름(아이템·설비)은 원본 표기 그대로 쓴다. 정규화하지 않는다.

사용:
  python tools/convert_md.py            # 변환 + 검증, 실패 항목이 있으면 종료 코드 1
  python tools/convert_md.py --check    # 파일을 쓰지 않고 검증만
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RECIPE_MD = ROOT / "source" / "endfieldrecipies.md"
LIMIT_MD = ROOT / "source" / "muleung_extraction_limits.md"
OUT_DIR = ROOT / "data"
REPORT = ROOT / "docs" / "convert_report.md"

SCHEMA_VERSION = 1

# 역방향 레시피를 자동 생성하는 설비(2026-12-18 재희 님 확인: 전환기는 모두 역방향 가능, 시간 동일).
REVERSIBLE_MACHINES = ("액체-기체 전환기", "고체-기체 전환기")

# md 섹션 제목 → kind
SECTION_KIND = {
    "자원 채집": "extract",
    "물류 설비": "logistics",
    "기초 생산": "craft",
    "명 / 회 / 형 환경 변환": "env_conversion",
    "합성과 제작": "craft",
    "기타": "special",
}

# 표 머리글 → 필드 이름. 섹션마다 열 구성이 달라 머리글로 찾는다.
HEADER_FIELD = {
    "해금 지역": "region",
    "생산 시설명": "machine",
    "소모 재료(Input)": "inputs",
    "소모 개수": "input_qty",
    "생산 품목 (Output)": "outputs",
    "공정 단계 (Tier)": "tier",
    "생산 시간 (초)": "time_s",
    "변환 시도 주기 (초)": "time_s",
    "회당 생산량": "output_qty",
    "초당 생산량 (PPS)": "pps",
    "분당 생산량 (PPM)": "ppm",
    "전력소비량": "power",
    "비고": "notes",
}

NUM_RE = re.compile(r"^-?\d+(?:\.\d+)?$")


class Issue:
    """보고서 한 줄. level: error(누락·파싱 실패) | mismatch(원본 내부 수치 불일치) | flag(해석 확인 필요)."""

    def __init__(self, level: str, where: str, msg: str):
        self.level, self.where, self.msg = level, where, msg

    def __repr__(self) -> str:  # pragma: no cover
        return f"[{self.level}] {self.where}: {self.msg}"


# ---------------------------------------------------------------------------
# md 표 읽기
# ---------------------------------------------------------------------------

def split_row(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def read_tables(text: str) -> list[dict]:
    """'## 제목' 아래의 md 표를 모두 읽는다. 행마다 원본 줄 번호를 남긴다."""
    tables, section = [], None
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            section = m.group(1)
        if line.lstrip().startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|\s*-{3}", lines[i + 1]):
            header = split_row(line)
            rows = []
            j = i + 2
            while j < len(lines) and lines[j].lstrip().startswith("|"):
                rows.append((j + 1, split_row(lines[j])))
                j += 1
            tables.append({"section": section, "header": header, "header_line": i + 1, "rows": rows})
            i = j
            continue
        i += 1
    return tables


def to_num(s: str):
    s = s.strip()
    return float(s) if NUM_RE.match(s) else None


def split_amp(s: str) -> list[str]:
    return [p.strip() for p in s.split("&")] if s.strip() not in ("", "-") else []


# ---------------------------------------------------------------------------
# 비고 해석: 명시적인 문장만 구조화하고, 나머지는 notes 원문에 남긴다.
# ---------------------------------------------------------------------------

def parse_note_rules(note: str) -> dict:
    r: dict = {}
    if "안정 환경 내에서만" in note:
        r["env"] = "stable"
    if "산성 환경 내에서만" in note:
        r["env"] = "acid"
    if "안정 환경 내에서는 분리 필터 사용량 반감" in note:
        r["env_effects"] = [{"env": "stable", "item": "분리 필터", "qty_factor": 0.5}]
    if "입력-출력 반대도 가능" in note:
        r["reversible"] = True
    m = re.search(r"기계 동작에 (.+?) (\d+(?:\.\d+)?) ?PPM을 소모", note)
    if m:
        r["upkeep"] = [{"item": m.group(1), "ppm": float(m.group(2))}]
    m = re.search(r"전력발전량: ?(\d+)", note)
    if m:
        r["fuel_power"] = int(m.group(1))
    m = re.search(r"(\S+) 최대 (\d+)개 설치 가능", note)
    if m:
        r["machine_limit"] = {"machine": m.group(1), "max": int(m.group(2))}
    m = re.search(r"반응기 슬롯 (\d+)개 중 (\d+)개 사용", note)
    if m:
        r["slots"] = {"capacity": int(m.group(1)), "used": int(m.group(2))}
    m = re.search(r"최대 (\d+)슬롯까지 사용 가능", note)
    if m:
        r["slots"] = {"capacity": int(m.group(1))}
    return r


# ---------------------------------------------------------------------------
# 행 → 레코드
# ---------------------------------------------------------------------------

def row_to_record(kind: str, section: str, fields: dict, line_no: int, issues: list[Issue]) -> dict:
    where = f"L{line_no}"
    rec: dict = {
        "kind": kind,
        "section": section,
        "region": fields.get("region", ""),
        "machine": fields.get("machine", ""),
        "source_line": line_no,
        "raw": fields,
    }
    notes = fields.get("notes", "")
    if notes:
        rec["notes"] = notes

    tier = to_num(fields.get("tier", ""))
    if tier is not None:
        rec["tier"] = tier
    power = to_num(fields.get("power", ""))
    if power is not None:
        rec["power"] = power

    if kind == "logistics":
        rec["time_s"] = to_num(fields["time_s"])
        rec["per_cycle"] = to_num(fields["output_qty"])
        rec["ppm"] = to_num(fields["ppm"])
        rec["medium"] = "pipe" if "파이프" in rec["machine"] else "belt"
        _check_rate(rec["per_cycle"], rec["time_s"], [fields["ppm"]], where, issues)
        return rec

    if kind in ("env_conversion", "special"):
        # 수치가 문장으로 들어 있는 행. 원문을 raw 로 보존하고 고정 필드만 꺼낸다.
        rec["inputs_raw"] = fields.get("inputs", "")
        rec["outputs_raw"] = fields.get("outputs", "")
        rec["time_s"] = to_num(fields.get("time_s", ""))
        rec["rules"] = parse_note_rules(notes)
        if kind == "env_conversion":
            rec["inputs"] = [{"item": fields["inputs"], "qty": to_num(fields["input_qty"])}]
            rec["outputs"] = [{"item": fields["outputs"], "qty": to_num(fields["output_qty"])}]
            rec["env_area"] = {"명 환경(명회로)": "ming", "회 환경(명회로)": "hui"}.get(rec["machine"], "heng")
        return rec

    # extract / craft
    in_names = split_amp(fields.get("inputs", ""))
    out_names = split_amp(fields.get("outputs", ""))
    time_s = to_num(fields.get("time_s", ""))
    rec["time_s"] = time_s
    if time_s is None:
        issues.append(Issue("error", where, f"생산 시간 숫자 아님: {fields.get('time_s')!r}"))

    if kind == "extract":
        # 입력은 '… 광산 지점' / '… 보관 지점' 같은 채취 지점
        rec["node"] = fields.get("inputs", "")
        rec["inputs"] = []
    else:
        in_qty = split_amp(fields.get("input_qty", ""))
        if len(in_qty) != len(in_names):
            issues.append(Issue("error", where, f"입력 이름 {len(in_names)}개와 소모 개수 {len(in_qty)}개가 맞지 않음"))
        rec["inputs"] = []
        for n, q in zip(in_names, in_qty):
            v = to_num(q)
            if v is None:
                issues.append(Issue("error", where, f"소모 개수 숫자 아님: {q!r}"))
            rec["inputs"].append({"item": n, "qty": v})

    out_qty_raw = fields.get("output_qty", "")
    outputs = []
    if out_names and len(out_names) == 1 and " 또는 " in out_names[0]:
        # 확률 출력: 'A 또는 B' + '2.0 (50% 맑은 / 50% 탁한)'
        alts = [a.strip() for a in out_names[0].split(" 또는 ")]
        mq = re.match(r"^\s*(\d+(?:\.\d+)?)\s*\((.*)\)\s*$", out_qty_raw)
        probs = [float(p) / 100 for p in re.findall(r"(\d+(?:\.\d+)?)%", mq.group(2))] if mq else []
        if not mq or len(probs) != len(alts):
            issues.append(Issue("error", where, f"확률 출력 해석 실패: {out_qty_raw!r}"))
        else:
            q = float(mq.group(1))
            outputs = [{"item": a, "qty": q, "prob": p} for a, p in zip(alts, probs)]
            issues.append(Issue("flag", where, f"확률 출력으로 해석: {[(o['item'], o['qty'], o['prob']) for o in outputs]}"))
    elif out_names:
        oq = split_amp(out_qty_raw)
        if len(oq) != len(out_names):
            issues.append(Issue("error", where, f"출력 이름 {len(out_names)}개와 회당 생산량 {len(oq)}개가 맞지 않음"))
        for n, q in zip(out_names, oq):
            v = to_num(q)
            if v is None:
                issues.append(Issue("error", where, f"회당 생산량 숫자 아님: {q!r}"))
            outputs.append({"item": n, "qty": v})
    rec["outputs"] = outputs
    rec["rules"] = parse_note_rules(notes)
    if rec["rules"].get("env"):
        rec["env"] = rec["rules"]["env"]
    else:
        rec["env"] = None

    # 표에 적힌 PPS/PPM 과 계산값(회당 생산량 ÷ 시간) 대조
    if outputs and time_s:
        if outputs[0].get("prob") is not None:
            _check_rate(sum(o["qty"] * o["prob"] for o in outputs), time_s, [fields.get("ppm", "")], where, issues, prefix=True)
        else:
            for idx, o in enumerate(outputs):
                ppm_cells = split_amp(fields.get("ppm", ""))
                pps_cells = split_amp(fields.get("pps", ""))
                if o["qty"] is None:
                    continue
                if idx < len(ppm_cells):
                    _check_rate(o["qty"], time_s, [ppm_cells[idx]], f"{where} {o['item']}", issues)
                if idx < len(pps_cells):
                    _check_rate(o["qty"], time_s, [pps_cells[idx]], f"{where} {o['item']}", issues, per_second=True)
    return rec


def _check_rate(qty, time_s, cells, where, issues, per_second=False, prefix=False):
    if qty is None or not time_s:
        return
    calc = qty / time_s * (1 if per_second else 60)
    for c in cells:
        m = re.match(r"^\s*(\d+(?:\.\d+)?)", c) if prefix else None
        v = float(m.group(1)) if m else to_num(c)
        if v is None:
            continue
        if not math.isclose(v, calc, rel_tol=1e-6, abs_tol=1e-6):
            unit = "PPS" if per_second else "PPM"
            issues.append(Issue("mismatch", where, f"표의 {unit} {c} ≠ 계산값 {calc:g} (회당 {qty:g} / {time_s:g}초)"))


# ---------------------------------------------------------------------------
# 레코드 id
# ---------------------------------------------------------------------------

def make_ids(records: list[dict], issues: list[Issue]) -> None:
    seen: dict[str, int] = {}
    for r in records:
        ins = "+".join(i["item"] for i in r.get("inputs", [])) or r.get("node") or r.get("inputs_raw") or "-"
        outs = "+".join(o["item"] for o in r.get("outputs", [])) or r.get("outputs_raw") or "-"
        base = f"{r['machine']}:{ins}>{outs}"
        if base in seen:
            seen[base] += 1
            issues.append(Issue("flag", f"L{r['source_line']}", f"같은 설비·입출력 조합 중복 행: {base}"))
            base = f"{base}#{seen[base]}"
        else:
            seen[base] = 1
        r["id"] = base


# ---------------------------------------------------------------------------
# 채취 상한 문서
# ---------------------------------------------------------------------------

def convert_limits(text: str, issues: list[Issue]) -> dict:
    regions: dict = {}
    for t in read_tables(text):
        sec = t["section"]
        if sec not in ("무릉", "4번 협곡"):
            continue  # '지역 비교' 표는 대조용으로만 쓴다
        idx = {h: k for k, h in enumerate(t["header"])}
        res = {}
        for line_no, cells in t["rows"]:
            name = cells[idx["자원"]]
            ppm = to_num(cells[idx["이론 채취량 (PPM)"]])
            pps = to_num(cells[idx["PPS"]])
            nodes = to_num(cells[idx["고순도 지점 환산 수"]])
            res[name] = {
                "ppm": ppm,
                "machine": cells[idx["채취 설비"]],
                "notes": cells[idx["비고"]],
                "source_line": line_no,
            }
            if ppm is not None and pps is not None and not math.isclose(ppm / 60, pps, abs_tol=1e-3):
                issues.append(Issue("mismatch", f"limits L{line_no}", f"{name}: PPS {pps} ≠ PPM/60 {ppm/60:g}"))
            if ppm is not None and nodes is not None and not math.isclose(ppm / 20, nodes):
                issues.append(Issue("mismatch", f"limits L{line_no}", f"{name}: 지점 환산 수 {nodes} ≠ PPM/20"))
        regions[sec] = {"extraction_ppm": res}
    # '지역 비교' 표와 지역별 표 대조
    for t in read_tables(text):
        if t["section"] != "지역 비교":
            continue
        hdr = t["header"]
        for line_no, cells in t["rows"]:
            for col, reg in ((1, hdr[1]), (2, hdr[2])):
                v = to_num(cells[col])
                got = regions.get(reg, {}).get("extraction_ppm", {}).get(cells[0], {}).get("ppm", 0.0)
                if v is not None and not math.isclose(v, got or 0.0):
                    issues.append(Issue("mismatch", f"limits L{line_no}", f"지역 비교 표 {reg} {cells[0]} {v} ≠ 지역 표 {got}"))
    return regions


# ---------------------------------------------------------------------------
# 검증: 원본 표의 모든 데이터 행이 레코드로 1:1 옮겨졌는지, raw 가 원문과 같은지
# ---------------------------------------------------------------------------

def verify(text: str, records: list[dict], issues: list[Issue]) -> dict:
    tables = [t for t in read_tables(text) if t["section"] in SECTION_KIND]
    md_rows = {ln: cells for t in tables for ln, cells in t["rows"]}
    rec_by_line = {r["source_line"]: r for r in records}
    missing = sorted(set(md_rows) - set(rec_by_line))
    extra = sorted(set(rec_by_line) - set(md_rows))
    for ln in missing:
        issues.append(Issue("error", f"L{ln}", "원본 행이 레코드로 옮겨지지 않음(누락)"))
    for ln in extra:
        issues.append(Issue("error", f"L{ln}", "원본에 없는 레코드"))
    # raw 셀 재대조 + 숫자 재파싱 대조
    for ln, r in rec_by_line.items():
        cells = md_rows.get(ln)
        if cells is None:
            continue
        raw_vals = list(r["raw"].values())
        if raw_vals != cells[: len(raw_vals)]:
            issues.append(Issue("error", f"L{ln}", "raw 셀이 원문과 다름"))
        if r["kind"] == "craft":
            ins = [i["item"] for i in r["inputs"]]
            if " & ".join(ins) != r["raw"].get("inputs", "").strip() and ins:
                issues.append(Issue("error", f"L{ln}", "입력 이름 재조합이 원문과 다름"))
            qs = split_amp(r["raw"].get("input_qty", ""))
            if [to_num(q) for q in qs] != [i["qty"] for i in r["inputs"]]:
                issues.append(Issue("error", f"L{ln}", "소모 개수 재대조 실패"))
    per_section: dict[str, list[int]] = {}
    for t in tables:
        per_section.setdefault(t["section"], [0, 0])[0] += len(t["rows"])
    for r in records:
        per_section[r["section"]][1] += 1
    return {"md_rows": len(md_rows), "records": len(records), "missing": missing, "extra": extra, "per_section": per_section}


def find_name_variants(records: list[dict], issues: list[Issue]) -> None:
    """공백만 다른 이름(예: '장비부품' / '장비 부품')을 찾는다. 고치지 않고 보고만 한다."""
    names: dict[str, set[str]] = {}
    for r in records:
        for io in r.get("inputs", []) + r.get("outputs", []):
            names.setdefault(io["item"].replace(" ", ""), set()).add(io["item"])
    for key, variants in sorted(names.items()):
        if len(variants) > 1:
            issues.append(Issue("flag", "names", f"공백만 다른 이름: {sorted(variants)}"))


# ---------------------------------------------------------------------------

def make_reverse(records: list[dict], issues: list[Issue]) -> list[dict]:
    """전환기 레시피의 입력·출력을 맞바꾼 역방향 레코드를 만든다.

    원본 행이 아니므로 raw 는 없고 derived 에 근거를 남긴다. 확률 출력은 뒤집지 않는다.
    """
    existing = {r["id"] for r in records}
    out = []
    for r in records:
        if r["kind"] != "craft" or r["machine"] not in REVERSIBLE_MACHINES:
            continue
        if any(o.get("prob") is not None for o in r["outputs"]):
            issues.append(Issue("flag", f"L{r['source_line']}", "확률 출력이 있어 역방향을 만들지 않음"))
            continue
        rev = {k: v for k, v in r.items() if k not in ("raw", "id", "notes", "tier")}
        rev["inputs"] = [{"item": o["item"], "qty": o["qty"]} for o in r["outputs"]]
        rev["outputs"] = [{"item": i["item"], "qty": i["qty"]} for i in r["inputs"]]
        rev["rules"] = {k: v for k, v in r["rules"].items() if k != "reversible"}
        rev["derived"] = {"from": r["id"], "rule": "reverse"}
        ins = "+".join(i["item"] for i in rev["inputs"])
        outs = "+".join(o["item"] for o in rev["outputs"])
        rev["id"] = f"{r['machine']}:{ins}>{outs}"
        if rev["id"] in existing:
            continue  # 원본에 이미 그 방향 행이 있으면 원본을 쓴다
        existing.add(rev["id"])
        out.append(rev)
    return out


def convert(recipe_text: str, limit_text: str):
    issues: list[Issue] = []
    records = []
    for t in read_tables(recipe_text):
        kind = SECTION_KIND.get(t["section"])
        if kind is None:
            continue
        fields_order = []
        for h in t["header"]:
            if h not in HEADER_FIELD:
                issues.append(Issue("error", f"L{t['header_line']}", f"알 수 없는 머리글: {h!r}"))
            fields_order.append(HEADER_FIELD.get(h, h))
        for line_no, cells in t["rows"]:
            if len(cells) != len(fields_order):
                issues.append(Issue("error", f"L{line_no}", f"열 수 {len(cells)} ≠ 머리글 {len(fields_order)}"))
            fields = dict(zip(fields_order, cells))
            records.append(row_to_record(kind, t["section"], fields, line_no, issues))
    make_ids(records, issues)
    find_name_variants(records, issues)
    summary = verify(recipe_text, records, issues)
    derived = make_reverse(records, issues)
    summary["derived"] = len(derived)
    records = records + derived
    regions = convert_limits(limit_text, issues)
    # 액체류는 채취 상한 없음(원본 '지역 상한 미기재', 2026-12-18 확인). 양수기 채취 대상 액체를 지역별로 표시한다.
    for r in records:
        if r["kind"] == "extract" and "양수기" in r["machine"] and r["region"] in regions:
            lst = regions[r["region"]].setdefault("unlimited", [])
            for o in r["outputs"]:
                if o["item"] not in lst:
                    lst.append(o["item"])
    return records, regions, issues, summary


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def write_report(summary: dict, issues: list[Issue]) -> str:
    lines = [
        "# convert_md.py 변환 보고",
        "",
        f"- 원본: `source/endfieldrecipies.md` (sha256 `{sha256(RECIPE_MD)[:12]}`), "
        f"`source/muleung_extraction_limits.md` (sha256 `{sha256(LIMIT_MD)[:12]}`)",
        f"- 원본 표 데이터 행: **{summary['md_rows']}**, 변환 레코드: **{summary['records']}**, "
        f"누락: **{len(summary['missing'])}**, 원본에 없는 레코드: **{len(summary['extra'])}**",
        f"- 자동 생성 역방향 레코드(전환기): **{summary.get('derived', 0)}** (원본 행 수와 별도)",
        "",
        "| 섹션 | 원본 행 | 레코드 |",
        "| --- | --- | --- |",
    ]
    for sec, (a, b) in summary["per_section"].items():
        lines.append(f"| {sec} | {a} | {b} |")
    for level, title in (("error", "오류(누락·파싱 실패)"), ("mismatch", "원본 내부 수치 불일치"), ("flag", "해석 확인 필요")):
        items = [i for i in issues if i.level == level]
        lines += ["", f"## {title}: {len(items)}건", ""]
        lines += [f"- {i.where}: {i.msg}" for i in items] or ["- 없음"]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="파일을 쓰지 않고 검증만 한다")
    args = ap.parse_args(argv)

    records, regions, issues, summary = convert(
        RECIPE_MD.read_text(encoding="utf-8"), LIMIT_MD.read_text(encoding="utf-8"))
    report = write_report(summary, issues)
    errors = [i for i in issues if i.level == "error"]

    if not args.check:
        OUT_DIR.mkdir(exist_ok=True)
        meta = {
            "schema_version": SCHEMA_VERSION,
            "game_version": "1.7",
            "generated_by": "tools/convert_md.py",
        }
        (OUT_DIR / "recipes.json").write_text(json.dumps(
            {"meta": {**meta, "source": "source/endfieldrecipies.md", "source_sha256": sha256(RECIPE_MD)},
             "recipes": records}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        (OUT_DIR / "regions.json").write_text(json.dumps(
            {"meta": {**meta, "source": "source/muleung_extraction_limits.md", "source_sha256": sha256(LIMIT_MD)},
             "regions": regions}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        REPORT.parent.mkdir(exist_ok=True)
        REPORT.write_text(report, encoding="utf-8")

    print(f"원본 행 {summary['md_rows']} / 레코드 {summary['records']} (+역방향 {summary['derived']}) / 누락 {len(summary['missing'])} / "
          f"오류 {len(errors)} / 수치 불일치 {sum(i.level == 'mismatch' for i in issues)} / "
          f"확인 필요 {sum(i.level == 'flag' for i in issues)}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
