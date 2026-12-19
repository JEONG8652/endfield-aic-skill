"""자동 배치(layout) 테스트.

배치 결과는 검증기를 통과해야만 결과로 친다.
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from endfield_factory import layout as L  # noqa: E402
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

    def test_base_warehouse_and_core(self):
        """거점 초안: 외부 벨트 대신 창고 포트(4번 협곡은 테두리 라인 옆, 무릉은 라인을 직접 깜)와 코어."""
        for base, region, core in (("valley4_refugee_shelter", "4번 협곡", "sp_sub_hub_1"), ("무릉성", "무릉", "sp_hub_1")):
            r = dict(req("canyon_battery_6"), base=base, region=region)
            lay, info = L.auto_layout(r)
            res = validate_layout(lay)
            self.assertTrue(res["ok"], [e["msg"] for e in res["errors"]])
            ids = [m["id"] for m in lay["machines"]]
            self.assertEqual(ids.count(core), 1)
            self.assertIn("loader_1", ids)
            self.assertIn("unloader_1", ids)
            self.assertFalse([ln for ln in lay["belts"] if "from" in ln or "to" in ln])
            if region == "무릉":
                self.assertIn("log_hongs_bus_source", ids)
            self.assertTrue(res["report"]["warehouse"]["in_ppm"])

    def test_base_natural_outlet(self):
        """무릉 거점 초안: 자연채취(청정수·기체) 외부 파이프는 부지 안 짝 없는 암관 출구로 바뀐다."""
        for name, base in (("muleung_copper_liquid", "무릉성"), ("muleung_converter", "옛댐")):   # 식양 기체는 옛댐에만
            lay, _ = L.auto_layout(dict(req(name), base=base))
            res = validate_layout(lay)
            self.assertTrue(res["ok"], [e["msg"] for e in res["errors"]])
            self.assertTrue([m for m in lay["machines"] if m["id"] == "udpipe_unloader_1"])
            self.assertFalse([ln for ln in lay["pipes"] if ln.get("from") == "external"])
            self.assertFalse([w for w in res["warnings"] if w["code"] == "자연채취는 암관으로"])
            self.assertEqual(res["report"]["score"]["parts"]["natural_excess"], 0)

    def test_base_natural_minimal(self):
        """자연채취 출구 최소: 기체 설비 여럿도 출구 ceil(합계/120)개 → 분류기·컨트롤 포트로 나눠 각자 제 몫.
        옛댐 식양 기체는 고농도 5 · 저농도 5 = 150 PPM."""
        for n, outs_want in ((2, 1), (3, 1)):     # 72, 108 PPM → 출구 1개
            r = {"region": "무릉", "base": "옛댐", "name": f"gas{n}",
                 "machines": [{"recipe": "고체-기체 전환기:식양 기체>식양", "count": n}]}
            lay, _ = L.auto_layout(r)
            res = validate_layout(lay)
            self.assertTrue(res["ok"], [e["msg"] for e in res["errors"]])
            outs = [m for m in lay["machines"] if m["id"] == "udpipe_unloader_1"]
            self.assertEqual(len(outs), outs_want)
            self.assertIn("pipe_splitter", {m["id"] for m in lay["machines"]})
            self.assertIn("pipe_admission", {m["id"] for m in lay["machines"]})
            self.assertEqual(res["report"]["score"]["parts"]["natural_excess"], 0)
            self.assertFalse([w for w in res["warnings"] if w["code"] in ("입력 부족", "정체")], res["warnings"])
            # 파이프는 최대 유량으로 흘리려 하므로 묶음보다 적게 쓰는 갈래는 모두 컨트롤 포트로 막아야 한다
            bad = json.loads(json.dumps(lay, ensure_ascii=False))
            for m in bad["machines"]:
                if m["id"] == "pipe_admission":
                    m.pop("rate", None)
            self.assertIn("컨트롤 포트 필요", {e["code"] for e in validate_layout(bad)["errors"]})
        with self.assertRaises(L.LayoutError):    # 무릉성에는 식양 기체 채취 지점이 없다
            L.auto_layout({"region": "무릉", "base": "무릉성", "machines": [{"recipe": "고체-기체 전환기:식양 기체>식양", "count": 1}]})

    def test_warehouse_out_low_consumer(self):
        """적게 쓰는 설비(작동 부품 6, 중식양 12): 출력 포트는 늘 30이므로 컨트롤 포트가 양을 정한다.
        좁아서 못 끼우면 간격을 넓혀 다시 깐다. 컨트롤 포트를 빼면 '컨트롤 포트 필요'."""
        r = {"region": "무릉", "base": "무릉성", "name": "t",
             "machines": [{"recipe": "장비 부품 합성기(무릉):작동 부품+중식양>작동 장비 부품", "count": 1}]}
        lay, _ = L.auto_layout(r)
        res = validate_layout(lay)
        self.assertTrue(res["ok"], [e["msg"] for e in res["errors"]])
        adm = sorted(m["rate"] for m in lay["machines"] if m["id"] == "log_admission")
        self.assertEqual(adm, [6.0, 12.0])
        self.assertFalse([b for b in lay["belts"] if "rate" in b])
        for a in [m for m in lay["machines"] if m["id"] == "log_admission"]:      # 컨트롤 포트를 벨트 칸으로 바꿈
            lay["machines"].remove(a)
            near = lambda c: abs(c[0] - a["x"]) + abs(c[1] - a["y"]) == 1
            h = next(b for b in lay["belts"] if b["path"] and near(b["path"][-1]))
            t = next(b for b in lay["belts"] if b["path"] and near(b["path"][0]) and b is not h)
            h["path"] += [[a["x"], a["y"]]] + t["path"]
            lay["belts"].remove(t)
        codes = [e["code"] for e in validate_layout(lay)["errors"]]
        self.assertEqual(codes.count("컨트롤 포트 필요"), 2)

    def test_warehouse_out_admission(self):
        """창고 출력 포트는 벨트 최대(30)로 흘리려 하므로 적게 꺼내는 줄에 아이템 컨트롤 포트."""
        r = {"region": "무릉", "base": "무릉성", "name": "t",
             "machines": [{"recipe": "분쇄기:야침>야침 가루", "count": 1, "util": 0.4}]}
        lay, _ = L.auto_layout(r)
        res = validate_layout(lay)
        self.assertTrue(res["ok"], [e["msg"] for e in res["errors"]])
        adm = [m for m in lay["machines"] if m["id"] == "log_admission"]
        self.assertEqual(len(adm), 1)
        self.assertLess(adm[0]["rate"], 30)
        self.assertFalse([b for b in lay["belts"] if "rate" in b])     # 출력 포트는 양을 정할 수 없다
        bad = json.loads(json.dumps(lay, ensure_ascii=False))
        for m in bad["machines"]:
            if m["id"] == "log_admission":
                m.pop("rate")          # 통과 속도가 없으면 포트가 30을 다 흘려 분쇄기가 최대로 돈다
        self.assertFalse(validate_layout(bad)["ok"])
        bad2 = json.loads(json.dumps(lay, ensure_ascii=False))
        bad2["machines"] = [m for m in bad2["machines"] if m["id"] != "log_admission"]
        bad2["belts"][0]["rate"] = 12  # 줄에 양을 적어도 출력 포트는 따르지 않는다
        self.assertIn("출력 포트 양 설정 불가", {e["code"] for e in validate_layout(bad2)["errors"]})

    def test_deterministic(self):
        a, _ = L.auto_layout(req("canyon_battery_6"))
        b, _ = L.auto_layout(req("canyon_battery_6"))
        self.assertEqual(a, b)

    def test_machine_pick_by_port_kinds(self):
        from endfield_factory import data as D
        from endfield_factory.validate import load_machines
        rec = {r["id"]: r for r in D.load()[0]}
        ms = load_machines()
        self.assertEqual(L.pick_machine(rec["액체-기체 전환기:식양 기체>액화 식양"], ms), "transmuter_1_liquidtrans")
        self.assertEqual(L.pick_machine(rec["액체-기체 전환기:액화 식양>식양 기체"], ms), "transmuter_1_gastrans")
        self.assertEqual(L.pick_machine(rec["성형기(무릉):적동 조각>적동 병"], ms), "shaper_1")
        self.assertEqual(L.pick_machine(rec["성형기(무릉):적동 조각+비활성 기체>적동 내압 캔"], ms), "shaper_1_gas")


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


if __name__ == "__main__":
    unittest.main()
