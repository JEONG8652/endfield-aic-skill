"""data/*.json 로드와 최소 스키마 검증."""
from __future__ import annotations

import json
import re
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"

BELT_PPM = 30.0   # 원본 '물류 설비' 컨베이어 벨트
PIPE_PPM = 120.0  # 원본 '물류 설비' 파이프

_FLUID_RE = re.compile(r"(기체|용액|청정수|오염수|폐액|액화 |산성 침적물|수증기)")


def phase(item: str) -> str:
    """아이템 상태: solid / liquid / gas. 병·캔에 담긴 것은 고체."""
    if "(" in item or not _FLUID_RE.search(item):
        return "solid"
    return "gas" if ("기체" in item or item == "수증기") else "liquid"


def lane_capacity(item: str) -> float:
    return BELT_PPM if phase(item) == "solid" else PIPE_PPM


def load(data_dir: Path | None = None) -> tuple[list[dict], dict]:
    d = Path(data_dir) if data_dir else DATA_DIR
    recipes = json.loads((d / "recipes.json").read_text(encoding="utf-8"))
    regions = json.loads((d / "regions.json").read_text(encoding="utf-8"))
    validate(recipes, regions)
    return recipes["recipes"], regions["regions"]


def load_bases(data_dir: Path | None = None) -> list[dict]:
    """거점(공장 부지) 크기 참고 값. data/bases.json(손으로 관리, 출처는 meta.sources)."""
    d = Path(data_dir) if data_dir else DATA_DIR
    return json.loads((d / "bases.json").read_text(encoding="utf-8"))["bases"]


def validate(recipes: dict, regions: dict) -> None:
    errs = []
    if recipes.get("meta", {}).get("schema_version") != 1:
        errs.append("recipes.json schema_version 이 1 이 아님")
    ids = set()
    for r in recipes.get("recipes", []):
        for k in ("id", "kind", "machine", "region"):
            if k not in r:
                errs.append(f"{r.get('id', '?')}: {k} 없음")
        if r.get("id") in ids:
            errs.append(f"id 중복: {r['id']}")
        ids.add(r.get("id"))
        if r.get("kind") == "craft":
            if not r.get("time_s"):
                errs.append(f"{r['id']}: time_s 없음")
            for io in r.get("inputs", []) + r.get("outputs", []):
                if not isinstance(io.get("qty"), (int, float)):
                    errs.append(f"{r['id']}: {io.get('item')} 수량 없음")
    for name, reg in regions.get("regions", {}).items():
        if "extraction_ppm" not in reg:
            errs.append(f"regions.json {name}: extraction_ppm 없음")
    if errs:
        raise ValueError("데이터 검증 실패:\n" + "\n".join(errs[:20]))
