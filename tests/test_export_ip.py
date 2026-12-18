"""IP 청사진 출력(export_ip) 테스트.

IP 시뮬레이션 왕복 검사는 IP clone 이 있을 때만 돈다: EF_IP_REPO=<IP clone 경로>.
"""
import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

from endfield_factory.export_ip import ExportError, _tile, to_blueprint  # noqa: E402

EX = ROOT / "examples"


def load(name):
    return json.loads((EX / name).read_text(encoding="utf-8"))


class TileTest(unittest.TestCase):
    def test_tiles_match_ip_port_definitions(self):
        # IP 정의(회전 0): 직선 = 서쪽 입력 → 동쪽 출력, 시계 = 동쪽 입력 → 북쪽 출력, 반시계 = 북쪽 입력 → 동쪽 출력
        self.assertEqual(_tile("belt", "E", "E"), ("belt_straight_1x1", 0))
        self.assertEqual(_tile("belt", "W", "N"), ("belt_turn_cw_1x1", 0))
        self.assertEqual(_tile("belt", "S", "E"), ("belt_turn_ccw_1x1", 0))
        self.assertEqual(_tile("belt", "N", "N"), ("belt_straight_1x1", 270))
        self.assertEqual(_tile("pipe", "S", "W"), ("pipe_turn_cw_1x1", 270))
        with self.assertRaises(ExportError):
            _tile("belt", "E", "W")


class ExportTest(unittest.TestCase):
    def test_canyon_demo(self):
        bp, notes = to_blueprint(load("canyon_demo_ok.json"))
        self.assertEqual(bp["schemaVersion"], 7)
        self.assertEqual(bp["baseId"], "valley4_protocol_core")
        ents = bp["entities"]
        self.assertEqual(list(ents), bp["entityOrder"])
        self.assertEqual(ents["F1"]["config"]["channelRecipes"]["default"], "r_furnace_iron_nugget_from_iron_ore_basic")
        self.assertEqual(sum(e["definitionId"].startswith("belt_") for e in ents.values()), 19)
        self.assertEqual(ents["pole1"]["definitionId"], "power_diffuser_1")
        self.assertTrue(any("외부 공급/반출" in n for n in notes))

    def test_bridge_cell_holds_only_bridge(self):
        bp, _ = to_blueprint(load("muleung_demo_ok.json"))
        at = [e for e in bp["entities"].values() if (e["position"]["x"], e["position"]["y"]) == (10, 12)]
        self.assertEqual([e["definitionId"] for e in at], ["log_connector"])
        self.assertEqual(bp["entities"]["L1"]["rotation"], 90)
        self.assertTrue(any(e["definitionId"] == "pipe_turn_ccw_1x1" for e in bp["entities"].values()))

    def test_fixtures(self):
        bp, _ = to_blueprint(load("muleung_demo_ok.json"), fixtures=True)
        src = bp["entities"]["test-source-광석 공급"]
        self.assertEqual(src["definitionId"], "cheat_infinite_solid")
        self.assertEqual(src["position"], {"x": 10, "y": 16})
        self.assertEqual(src["config"]["storageSlotGroups[1].slots[0].lock"], "item_copper_ore")
        self.assertEqual(bp["entities"]["test-source-청정수 공급"]["definitionId"], "cheat_infinite_liquid")
        self.assertEqual(bp["entities"]["test-sink-조각 반출"]["position"], {"x": 14, "y": 12})

    def test_refuses_invalid_layout(self):
        with self.assertRaises(ExportError):
            to_blueprint(load("canyon_demo_fail.json"))


@unittest.skipUnless(os.environ.get("EF_IP_REPO"), "EF_IP_REPO(IP clone) 없음")
class RoundTripTest(unittest.TestCase):
    def test_demos_match_ip_simulation(self):
        from ip_roundtrip import compare
        for name in ("canyon_demo_ok.json", "muleung_demo_ok.json"):
            r = compare(load(name), Path(os.environ["EF_IP_REPO"]))
            self.assertTrue(r["ok"], (name, r["problems"]))


if __name__ == "__main__":
    unittest.main()
