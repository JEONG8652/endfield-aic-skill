import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from endfield_factory import data as D, render as R, validate as V  # noqa: E402

RECIPES, REGIONS = D.load()
MACHINES = V.load_machines()


class TestMachines(unittest.TestCase):
    def test_every_recipe_machine_has_size(self):
        # 원본 md 의 레시피 설비 중 크기·포트가 없는 것은 휴대용 채굴기뿐(수동 이송이라 배치 대상 아님)
        known = {k for m in MACHINES.values() for k in m["name_ko"]}
        missing = {r["machine"] for r in RECIPES if r["kind"] in ("craft", "extract") and r["machine"] not in known}
        self.assertEqual(missing, {"휴대용 오리지늄 채굴기"})

    def test_verified_and_derived(self):
        for mid in ("furnance_1", "mix_pool_1", "xiranite_oven_1", "magic_spawner_1", "magic_spawner_2",
                    "magic_balancer_1", "power_diffuser_1"):
            self.assertTrue(MACHINES[mid]["verified"]["in_game"], mid)
        acid, pump = MACHINES["water_pump_acid_2"], MACHINES["water_pump_1"]
        self.assertEqual((acid["w"], acid["h"], acid["ports"]), (pump["w"], pump["h"], pump["ports"]))
        self.assertEqual(acid["power"], 20.0)

    def test_ports_well_formed(self):
        for m in MACHINES.values():
            for p in m["ports"]:
                self.assertIn(p["face"], "NESW", m["id"])
                self.assertIn(p["dir"], ("input", "output"))
                self.assertIn(p["lane"], ("belt", "pipe"))
                x, y = p["pos"]
                self.assertTrue(0 <= x < m["w"] and 0 <= y < m["h"], m["id"])
                # 포트는 설비 가장자리에서 바깥을 향한다
                dx, dy = V.DIRS[p["face"]]
                self.assertFalse(0 <= x + dx < m["w"] and 0 <= y + dy < m["h"], (m["id"], p))

    def test_power_matches_source(self):
        for r in RECIPES:
            if r.get("derived") or not r.get("power"):
                continue
            ms = [m for m in MACHINES.values() if r["machine"] in m["name_ko"]]
            for m in ms:
                self.assertEqual(m["power"], r["power"], (r["machine"], m["id"]))


class TestRender(unittest.TestCase):
    def test_svg_and_order(self):
        layout = json.loads((ROOT / "examples/canyon_demo_ok.json").read_text(encoding="utf-8"))
        res = V.validate_layout(layout)
        v = res.pop("_validator")
        s = R.svg(v, res, layout["name"])
        self.assertTrue(s.startswith("<svg") and "검증 통과" in s)
        order = R.build_order(v)
        self.assertEqual(order[0]["what"], "전력 기둥")
        whats = [o["uid"] for o in order]
        self.assertLess(whats.index("F1"), whats.index("P1"))  # 앞 공정부터
        self.assertIn("건설 순서", R.table(v, res))


if __name__ == "__main__":
    unittest.main()
