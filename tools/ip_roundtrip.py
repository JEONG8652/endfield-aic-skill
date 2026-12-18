#!/usr/bin/env python3
"""IP 왕복 검사: layout.json → IP 청사진(시험용 공급원·소각기 포함) → IP 시뮬레이션 → 우리 검증기 흐름과 비교.

확인하는 것
  1. IP 가 청사진을 읽는가(normalizeBlueprintDocument)
  2. IP 위상 진단이 없는가
  3. IP 전력 수요 = 우리 검증기 전력 수요
  4. 줄(벨트·파이프)마다 IP 시뮬레이션 유량 ≈ 우리 검증기 유량 (기본 허용 오차 0.5 PPM)

IP clone 에 tools/ip/ip_check.ts 를 잠시 복사해 `npx tsx` 로 실행하고 지운다. IP 코드는 저장소로 복사하지 않는다.

사용: python tools/ip_roundtrip.py examples/canyon_demo_ok.json --ip <IP clone> [--seconds 240]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from endfield_factory.export_ip import ExportError, load_ip_map, to_blueprint  # noqa: E402
from endfield_factory.validate import validate_layout  # noqa: E402


def run_ip(ip_repo: Path, blueprint: dict, seconds: int) -> dict:
    harness = ip_repo / "_ef_ip_check.ts"
    harness.write_text((ROOT / "tools" / "ip" / "ip_check.ts").read_text(encoding="utf-8"), encoding="utf-8")
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(blueprint, f, ensure_ascii=False)
        bp_path = f.name
    try:
        out = subprocess.run(["npx", "tsx", "--tsconfig", "tsconfig.app.json", harness.name, bp_path, str(seconds)],
                             cwd=ip_repo, capture_output=True, text=True, timeout=900)
    finally:
        harness.unlink(missing_ok=True)
        Path(bp_path).unlink(missing_ok=True)
    if out.returncode != 0:
        raise RuntimeError(f"IP 실행 실패(IP 저장소에서 npm ci 필요):\n{out.stderr[-2000:]}")
    line = [s for s in out.stdout.splitlines() if s.startswith("{")][-1]
    return json.loads(line)


def compare(layout: dict, ip_repo: Path, seconds: int = 240, tol: float = 0.5) -> dict:
    res = validate_layout(layout)
    v = res["_validator"]
    bp, notes = to_blueprint(layout, fixtures=True)
    ip = run_ip(ip_repo, bp, seconds)
    rows, problems = [], []
    if not ip.get("ok"):
        return {"ok": False, "problems": [f"IP 가 청사진을 읽지 못함({ip.get('stage')})"], "rows": [], "notes": notes}
    if ip["diagnostics"]:
        problems.append(f"IP 위상 진단 {len(ip['diagnostics'])}건: {ip['diagnostics'][:3]}")
    ours_power = res["report"]["power"]["demand"]
    if abs(ip["power"] - ours_power) > 1e-6:
        problems.append(f"전력 수요 차이: IP {ip['power']} / 우리 {ours_power}")
    items = load_ip_map()["items"]
    ours_lines = {ln["id"]: ln for ln in res["report"]["lines"]}
    for li, ln in enumerate(v.lines, 1):
        tiles = sorted((k for k in bp["entities"] if k.startswith(f"line{li}-")), key=lambda k: int(k.split("-")[1]))
        if not tiles:
            continue
        item_id = items.get(ln.get("item") or "")
        got = ip["perMinute"].get(f"out:{tiles[-1]}", {})
        ip_ppm = got.get(item_id, 0.0) if item_id else sum(got.values())
        our_ppm = ours_lines.get(ln["id"], {}).get("ppm") or 0.0
        ok = abs(ip_ppm - our_ppm) <= tol
        rows.append((ln["id"], ln.get("item"), our_ppm, ip_ppm, ok))
        if not ok:
            problems.append(f"{ln['id']}: 우리 {our_ppm:g} / IP {ip_ppm:g} PPM")
    return {"ok": not problems, "problems": problems, "rows": rows, "notes": notes,
            "power": (ours_power, ip["power"]), "entities": ip["entityCount"]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("layout", type=Path)
    ap.add_argument("--ip", type=Path, required=True, help="IndustrialPlanner clone 경로(npm ci 완료)")
    ap.add_argument("--seconds", type=int, default=240)
    ap.add_argument("--tol", type=float, default=0.5)
    a = ap.parse_args(argv)
    layout = json.loads(a.layout.read_text(encoding="utf-8"))
    try:
        r = compare(layout, a.ip, a.seconds, a.tol)
    except ExportError as e:
        print(f"내보내기 실패: {e}")
        return 1
    print(f"# IP 왕복 검사: {a.layout.name}")
    if "power" in r:
        print(f"엔티티 {r['entities']}개, 전력 수요 우리 {r['power'][0]:g} / IP {r['power'][1]:g}")
    print("| 줄 | 품목 | 우리 PPM | IP PPM | 일치 |\n| --- | --- | --- | --- | --- |")
    for lid, item, o, i, ok in r["rows"]:
        print(f"| {lid} | {item} | {o:g} | {i:g} | {'O' if ok else 'X'} |")
    for s in r["notes"]:
        print(f"- 참고: {s}")
    print("결과: 일치" if r["ok"] else "결과: 차이 있음\n" + "\n".join(f"- {p}" for p in r["problems"]))
    return 0 if r["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
