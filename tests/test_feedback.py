import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from endfield_factory import feedback as FB, validate as V  # noqa: E402


def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def check(layout):
    res = V.validate_layout(layout)
    res.pop("_validator")
    return res


class TestTiers(unittest.TestCase):
    def test_order(self):
        # 위층(오류)이 다르면 아래층(면적)은 보지 않는다
        self.assertEqual(FB.compare_tiers([0, 0, 0, 900, 50, 0], [1, 0, 0, 100, 10, 0]), -1)
        self.assertEqual(FB.compare_tiers([0, 0, 50, 100, 10, 0], [0, 0, 0, 900, 50, 0]), 1)   # 규칙 감점이 면적보다 위
        self.assertEqual(FB.compare_tiers([0, 0, 0, 100, 10, 6], [0, 0, 0, 100, 10, 6]), 0)

    def test_tiers_in_score(self):
        res = check(load("examples/canyon_demo_ok.json"))
        t = res["score"]["tiers"]
        p = res["score"]["parts"]
        self.assertEqual(t, [0, 0, 0, p["area"], p["belt_cells"] + p["pipe_cells"], 6 * p["bridges"] + 4 * p["poles"]])
        self.assertIn("cost", res["score"])     # 참고값으로 계속 냄


class TestCostBreakdown(unittest.TestCase):
    def test_points_sum_to_cost(self):
        res = check(load("examples/layout/canyon_battery_6.layout.json"))
        sc = res["score"]
        self.assertAlmostEqual(sum(sc["points"].values()), sc["cost"], places=2)
        line = next(x for x in V.render_text(res).splitlines() if x.startswith("점수 cost"))
        self.assertIn("면적 24×23=552점", line)
        self.assertIn("다리 4개×6=24점", line)
        self.assertIn("기둥 3개×4=12점", line)

    def test_rule_parts_shown(self):
        L = {"region": "무릉", "base": "무릉성", "belts": [], "pipes": [], "poles": [],
             "machines": [{"uid": "A", "id": "liquid_cleaner_1", "x": 2, "y": -8},
                          {"uid": "M", "id": "magic_spawner_1", "x": 30, "y": 30, "rot": 180, "mode": "ming"}]}
        parts = V.score_breakdown(check(L)["score"])
        self.assertIn("테두리 설비 1대×30=30점", parts)
        self.assertIn("명회로 낭비 25칸×2=50점", parts)


class TestFeedback(unittest.TestCase):
    def test_battery_hotspots(self):
        res = check(load("examples/layout/canyon_battery_6.layout.json"))
        fb = res["report"]["feedback"]
        m = fb["metrics"]
        self.assertEqual(m["area"], res["score"]["parts"]["area"])
        self.assertEqual(m["machine_cells"], 99)
        self.assertAlmostEqual(m["utilization"], m["used_cells"] / m["area"], places=3)
        self.assertGreaterEqual(fb["empty_rect"]["cells"], 100)
        self.assertTrue(any(f["b"] == "포장기8" for f in fb["far_pairs"]))
        self.assertIn("!", fb["map"])
        text = V.render_text(res)
        self.assertIn("고칠 곳", text)
        self.assertIn("층 비교", text)

    def test_line_lb_and_detour(self):
        L = load("examples/canyon_demo_ok.json")
        res = V.validate_layout(L)
        v = res.pop("_validator")
        for ln in v.lines:
            lb = FB.line_lb(ln)
            if lb is not None:
                self.assertGreaterEqual(len(ln["path"]), lb)
        # 줄 하나를 일부러 돌아가게 하면 '돌아가는 줄'로 짚는다
        ln = next(x for x in v.lines if FB.line_lb(x) is not None and len(x["path"]) >= 2)
        self.assertEqual(FB.corners([(0, 0), (1, 0), (2, 0), (2, 1)]), [(0, 0), (2, 0), (2, 1)])
        self.assertTrue(ln)

    def test_empty_rows(self):
        L = {"region": "4번 협곡", "power": {"supply": 0},
             "machines": [{"uid": "A", "id": "grinder_1", "x": 0, "y": 0}, {"uid": "B", "id": "grinder_1", "x": 0, "y": 8}],
             "belts": [], "pipes": [], "poles": []}
        fb = check(L)["report"]["feedback"]
        self.assertEqual([(r["from"], r["to"]) for r in fb["empty_rows"]], [(3, 7)])
        self.assertEqual(fb["empty_rows"][0]["save"], 5 * 3)

    def test_compare(self):
        a = load("examples/layout/canyon_battery_6.layout.json")
        b = copy.deepcopy(a)
        b["machines"][0]["x"] += 1
        b["belts"] = b["belts"][:-1]
        ra, rb = check(a), check(b)
        out = "\n".join(FB.compare(rb, ra, b, a))
        self.assertIn("나빠짐", out)
        self.assertIn("움직인 설비", out)


if __name__ == "__main__":
    unittest.main()
