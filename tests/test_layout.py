"""자동 배치(layout) 테스트.

배치 결과는 검증기를 통과해야만 결과로 친다. IP 시뮬레이션 왕복 검사는 IP clone 이 있을 때만 돈다:
EF_IP_REPO=<IP clone 경로>.
"""
import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

from endfield_factory import layout as L  # noqa: E402
from endfield_factory.export_ip import to_blueprint  # noqa: E402
from endfield_factory.validate import validate_layout  # noqa: E402

REQ = ROOT / "examples" / "layout"


def req(name):
    return json.loads((REQ / f"{name}.req.json").read_text(encoding="utf-8"))


_CACHE: dict = {}


def laid(name):
    if name not in _CACHE:
        _CACHE[name] = L.auto_layout(req(name))
    return _CACHE[name]


class WiringTest(unittest.TestCase):
    def test_equal_split_within_tolerance(self):
        # 생산 1.5 = 소비 1.5 처럼 같은 양이면 외부 줄 없이 바로 잇는다(반올림 오차는 무시)
        out = L.plan_item("x", "belt", [("A", 15.000004)], [("B", 15.0)], {"A": 2}, {"B": 2})
        self.assertEqual(out, [("A", "B", 15.000004)])

    def test_shortfall_gets_external_line(self):
        out = L.plan_item("x", "belt", [("A", 10.0)], [("B", 30.0)], {"A": 1}, {"B": 2})
        self.assertIn(("A", "B", 10.0), out)
        self.assertTrue(any(s == "ext" and d == "B" and abs(r - 20.0) < 1e-9 for s, d, r in out), out)

    def test_surplus_goes_external(self):
        out = L.plan_item("x", "belt", [("A", 30.0)], [("B", 15.0)], {"A": 2}, {"B": 1})
        self.assertEqual(sorted(out), [("A", "B", 15.0), ("A", "ext", 15.0)])

    def test_no_self_loop_for_upkeep(self):
        # 전환기가 만든 기체를 자기 상시 소모 포트로 되돌리지 않는다(처음에 시작하지 못함) → 외부 공급
        out = L.plan_item("g", "pipe", [("C", 30.0)], [("C" + L.UPK, 6.0)], {"C": 2}, {"C" + L.UPK: 1})
        self.assertIn(("ext", "C" + L.UPK, 6.0), out)
        self.assertFalse(any(s == "C" for s, d, _ in out if d != "ext"), out)


class LayoutTest(unittest.TestCase):
    def check(self, name):
        lay, info = laid(name)
        res = validate_layout(lay)
        self.assertTrue(res["ok"], [e["msg"] for e in res["errors"]])
        self.assertTrue(info["ok"])
        return lay, info, res

    def test_canyon_battery(self):
        lay, info, _ = self.check("canyon_battery_6")
        self.assertEqual(sum(1 for m in lay["machines"] if "connector" not in m["id"]), 8)
        self.assertGreaterEqual(info["poles"], 1)

    def test_muleung_pipes_replicated(self):
        lay, info, _ = self.check("muleung_copper_liquid")
        self.assertEqual(info["unit_copies"], 2)      # 2+2 → 단위(1+1) × 2
        self.assertTrue(lay["pipes"])

    def test_converter_upkeep_port(self):
        lay, _, res = self.check("muleung_converter")
        v = res["_validator"]
        ups = [ln for ln in v.lines if isinstance(ln.get("dst"), tuple)
               and ln["dst"][0].ports[ln["dst"][1]].get("group") == "consume_input"]
        self.assertEqual(len(ups), 1)
        self.assertEqual(ups[0]["spec"].get("from"), "external")
        self.assertAlmostEqual(ups[0]["spec"]["rate"], 6.0)   # 가동률과 무관한 대당 6 PPM

    def test_seed_loop(self):
        self.check("muleung_seed_loop")

    def test_deterministic(self):
        a, _ = L.auto_layout(req("canyon_battery_6"))
        b, _ = L.auto_layout(req("canyon_battery_6"))
        self.assertEqual(a, b)

    def test_exportable(self):
        bp, _ = to_blueprint(laid("canyon_battery_6")[0])
        self.assertEqual(bp["baseId"], "valley4_protocol_core")

    def test_reactor_export_channel_and_output_filter(self):
        # IP 반응기(mix_pool_1)는 레시피 채널이 ch1~ch4 이고, 출력 포트마다 내보낼 품목(acceptRule)을 정해야 흐른다
        lay, info = L.auto_layout({"region": "무릉", "machines": [
            {"recipe": "반응기:청정수+야침 가루>야침 용액", "count": 1}]})
        self.assertTrue(info["ok"])
        bp, _ = to_blueprint(lay)
        cfg = next(e["config"] for e in bp["entities"].values() if e["definitionId"] == "mix_pool_1")
        self.assertIn("ch1", cfg["channelRecipes"])
        rules = [v for k, v in cfg.items() if k.endswith(".acceptRule")]
        self.assertEqual(rules, [{"base": {"kind": "item", "itemId": "item_liquid_plant_grass_2"}, "exclude": []}])

    def test_seed_priming_only_with_fixtures(self):
        lay = laid("muleung_seed_loop")[0]
        plain, _ = to_blueprint(lay)
        test, notes = to_blueprint(lay, fixtures=True)
        key = "storageSlotGroups[0].slots[0].initialCount"
        self.assertFalse(any(key in e["config"] for e in plain["entities"].values()))
        self.assertTrue(any(e["config"].get(key) == 50 for e in test["entities"].values()))


class FromRatesTest(unittest.TestCase):
    def test_skips_out_of_scope_and_adds_bank_power(self):
        res = {"power_generated": 300.0, "power_base": 200.0, "stages": [
            {"id": "정련로:페리움 광석>페리움 조각", "unit": "대", "count": 1.5, "count_int": 2, "machine": "정련로"},
            {"id": "열에너지 뱅크:중용량 협곡 배터리", "unit": "대", "count": 1, "count_int": 1, "machine": "열에너지 뱅크"},
            {"id": "영역:heng", "unit": "영역", "count": 0.1, "count_int": 1, "machine": "형 영역"},
        ]}
        r, skipped = L.request_from_rates(res, "4번 협곡")
        self.assertEqual([m["recipe"] for m in r["machines"]], ["정련로:페리움 광석>페리움 조각"])
        self.assertAlmostEqual(r["machines"][0]["util"], 0.75)
        self.assertEqual(len(skipped), 2)
        self.assertAlmostEqual(r["power"]["extra"], 100.0)


@unittest.skipUnless(os.environ.get("EF_IP_REPO"), "EF_IP_REPO(IP clone 경로)가 없으면 건너뜀")
class RoundTripTest(unittest.TestCase):
    def test_layouts_match_ip_simulation(self):
        from ip_roundtrip import compare
        for name in ("canyon_battery_6", "muleung_copper_liquid", "muleung_seed_loop"):
            r = compare(laid(name)[0], Path(os.environ["EF_IP_REPO"]))
            self.assertTrue(r["ok"], (name, r["problems"]))


if __name__ == "__main__":
    unittest.main()
