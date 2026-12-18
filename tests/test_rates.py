"""rates.py 테스트: 원본 규칙 예시, 수지 보존, 지역 상한, 회귀 사례."""
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from endfield_factory import data as D, lp, rates as R  # noqa: E402

RECIPES, REGIONS = D.load()


def solve(targets, maximize=None, region="무릉", **kw):
    return R.solve(RECIPES, REGIONS, region, targets, maximize or {}, use_scipy=False, **kw)


def raw(res, item):
    return next((r["used"] for r in res["raw_usage"] if r["item"] == item), 0.0)


class TestLP(unittest.TestCase):
    def test_small(self):
        r = lp.solve([-3, -2], A_ub=[[1, 1], [1, 3]], b_ub=[4, 6], use_scipy=False)
        self.assertEqual(r.status, "optimal")
        self.assertAlmostEqual(r.fun, -12.0)
        self.assertEqual(lp.solve([1], A_eq=[[1]], b_eq=[-1], use_scipy=False).status, "infeasible")


class TestRules(unittest.TestCase):
    def test_input_wait_cycle_example(self):
        # 원본 Notes: 2초 레시피, 재료 2개, 재료 2초에 1개 → 4초에 1회 → 0.25 PPS
        cyc = R.input_limited_cycle(2.0, {"재료": 2.0}, {"재료": 0.5})
        self.assertEqual(cyc, 4.0)
        self.assertEqual(1 / cyc, 0.25)

    def test_effective_cycle(self):
        k, u, eff = R.effective_cycle(2.0, 2.4)  # 2.4대분을 3대로 → 가동률 80%, 사이클 2.5초
        self.assertEqual(k, 3)
        self.assertAlmostEqual(u, 0.8)
        self.assertAlmostEqual(eff, 2.5)

    def test_phase(self):
        self.assertEqual(D.phase("식양 기체"), "gas")
        self.assertEqual(D.phase("청정수"), "liquid")
        self.assertEqual(D.phase("적동 병(청정수 담기 완료)"), "solid")
        self.assertEqual(D.lane_capacity("오염수"), 120.0)


class TestSolve(unittest.TestCase):
    def test_simple_chain(self):
        res = solve({"고급 야침 주사약": 6})
        self.assertEqual(res["status"], "optimal")
        pack = next(s for s in res["stages"] if s["id"].endswith(">고급 야침 주사약"))
        self.assertAlmostEqual(pack["count"], 1.0)
        self.assertAlmostEqual(raw(res, "적동 광석"), 120.0)
        self.assertEqual(res["violations"], [])

    def test_mass_balance(self):
        res = solve({"작동 부품": 20, "고급 야침 주사약": 5})
        bal = {}
        for s in res["stages"]:
            for k, v in s["outputs"].items():
                bal[k] = bal.get(k, 0) + v
            for k, v in s["inputs"].items():
                bal[k] = bal.get(k, 0) - v
        for r in res["raw_usage"]:
            bal[r["item"]] = bal.get(r["item"], 0) + r["used"]
        want = dict(res["targets"])
        for k, v in res["fixed_extra"].items():
            if not k.startswith("@"):
                want[k] = want.get(k, 0) + v
        for k, v in bal.items():
            self.assertAlmostEqual(v, want.get(k, 0.0), places=4, msg=k)

    def test_region_limit_battery(self):
        # 고운 오리지늄 가루 20/개 × 오리지늄 가루 2 → 오리지늄 광물 600 상한이면 최대 15 PPM
        self.assertEqual(solve({"고용량 무릉 배터리": 16.2}, power_balance=False)["status"], "infeasible")
        res = solve({}, {"고용량 무릉 배터리": 1}, power_balance=False)
        self.assertAlmostEqual(res["maximized"]["고용량 무릉 배터리"], 15.0, places=4)
        # 전력 수지 포함: 일부를 열에너지 뱅크에서 태운다
        res = solve({}, {"고용량 무릉 배터리": 1})
        self.assertLess(res["maximized"]["고용량 무릉 배터리"], 15.0)
        self.assertGreaterEqual(res["power_generated"] + 1e-6, res["power"])

    def test_liquid_sikyang_not_extracted(self):
        # 자연 채취 가능한 액체는 청정수·산성 침적물뿐(재희 님 확인, 2026-12-18)
        sup = R.raw_supply(RECIPES, REGIONS, "무릉")
        liquids = {k for k in sup if D.phase(k) == "liquid"}
        self.assertEqual(liquids, {"청정수", "산성 침적물"})

    def test_regression_muleung_max(self):
        # 명세 §3-7 무릉 최대 활용안. 기본 조건(재희 님 확인): 전력 자급, 분화 명회로.
        # 무재고전송: 고운 오리지늄 가루 1500/시간 = 25 PPM 외부 공급.
        tgt = {"작동 부품": 20, "중식양": 89.4, "고급 야침 주사약": 5}
        mx = {"고용량 무릉 배터리": 1, "중식양": 0.1, "작동 부품": 0.1}
        sup = {"고운 오리지늄 가루": 25.0}
        res = solve(tgt, mx, supply_extra=sup)
        self.assertEqual(res["status"], "optimal")
        # 정확한 값보다 합리성 검사(16.2 는 예전 이론치일 뿐, 재희 님 확인).
        # 생산 상한 = (오리지늄 광물 600/2 + 25)/20 = 16.25. 일부는 전력용으로 태우므로 순 산출은 그보다 작다
        # (현재 값: 생산 16.25, 순 15.28).
        made = sum(s["outputs"].get("고용량 무릉 배터리", 0) for s in res["stages"])
        net = res["maximized"]["고용량 무릉 배터리"]
        self.assertLessEqual(made, 16.25 + 1e-6)
        self.assertGreater(made, 15.5)
        self.assertTrue(14.0 < net < made, net)
        self.assertAlmostEqual(raw(res, "식양 기체"), 340.0, places=3)
        self.assertAlmostEqual(raw(res, "오리지늄 광물"), 600.0, places=3)
        self.assertGreaterEqual(res["power_generated"] + 1e-6, res["power"])
        self.assertEqual(res["violations"], [])
        # 참고: 전력을 외부에서 받는다면 예전 기준 16.2(16.25)와 같아진다
        res2 = solve(tgt, mx, supply_extra=sup, power_balance=False)
        self.assertAlmostEqual(res2["maximized"]["고용량 무릉 배터리"], 16.25, places=3)
        self.assertAlmostEqual(raw(res2, "적동 광석"), 600.0, places=3)

    def test_max_working_parts_copper_bound(self):
        res = solve({}, {"작동 부품": 1})
        self.assertAlmostEqual(res["maximized"]["작동 부품"], 30.0, places=4)
        self.assertAlmostEqual(raw(res, "적동 광석"), 600.0, places=3)

    def test_canyon_automatic_miners(self):
        res = solve({"대용량 협곡 배터리": 6}, region="4번 협곡")
        machines = {r["machine"] for r in res["raw_usage"]}
        self.assertNotIn("휴대용 오리지늄 채굴기", machines)
        self.assertEqual(solve({"적동 부품": 10}, region="4번 협곡")["status"], "infeasible")

class TestBases(unittest.TestCase):
    def test_bases(self):
        from endfield_factory.data import load_bases
        bs = load_bases()
        size = {b["id"]: (b["size"]["w"], b["size"]["h"], b["outer_ring"]) for b in bs}
        self.assertEqual(size["valley4_protocol_core"], (70, 70, 5))
        for k in ("valley4_refugee_shelter", "valley4_infra_outpost", "valley4_rebuilt_command"):
            self.assertEqual(size[k], (40, 40, 5))
        self.assertEqual(size["wuling_protocol_core"], (80, 80, 10))
        self.assertEqual(size["wuling_old_dam_construction_site"], (65, 65, 10))
        self.assertEqual({b["region"] for b in bs}, {"무릉", "4번 협곡"})


if __name__ == "__main__":
    unittest.main()
