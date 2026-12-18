"""AI 반복용 도우미(ports·route·poles)·점수·건설 안내서 테스트."""
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from endfield_factory import helpers as Hp  # noqa: E402
from endfield_factory.guide import guide_html, steps  # noqa: E402
from endfield_factory.validate import validate_layout  # noqa: E402

BASE = {"region": "4번 협곡", "area": {"w": 20, "h": 20}, "targets": {"페리움 부품": 30},
        "machines": [{"uid": "F1", "id": "furnance_1", "x": 3, "y": 3, "recipe": "정련로:페리움 광석>페리움 조각"},
                     {"uid": "P1", "id": "cmpt_mc_1", "x": 10, "y": 10, "recipe": "부품 가공기:페리움 조각>페리움 부품"}],
        "belts": [], "pipes": [], "poles": []}


def build():
    L = copy.deepcopy(BASE)
    Hp.add_route(L, Hp.route(L, "edge", "F1:0"), "페리움 광석", rate=30)
    Hp.add_route(L, Hp.route(L, "F1:3", "P1:1"), "페리움 조각")
    Hp.add_route(L, Hp.route(L, "P1:4", "edge"), "페리움 부품")
    for p in Hp.poles(L):
        L["poles"].append({"x": p["x"], "y": p["y"]})
    return L


class HelperTest(unittest.TestCase):
    def test_ports_out_cells(self):
        rows = {(r["uid"], r["port"]): r for r in Hp.ports(BASE)}
        self.assertEqual(rows[("F1", 0)]["out_cell"], [5, 2])     # 입력 포트(북) 바깥 칸
        self.assertEqual(rows[("F1", 3)]["dir"], "output")

    def test_route_build_passes_validation(self):
        L = build()
        res = validate_layout(L)
        self.assertTrue(res["ok"], [e["msg"] for e in res["errors"]])
        self.assertEqual(res["score"]["outputs_ppm"], {"페리움 부품": 30.0})
        self.assertEqual(res["score"]["shortfall_ppm"], {})

    def test_route_crosses_with_bridge(self):
        L = copy.deepcopy(BASE)
        L["belts"].append({"id": "가로", "item": "페리움 광석", "path": [[x, 8] for x in range(0, 20)],
                           "from": "external", "to": "external", "rate": 1})
        r = Hp.route(L, "F1:3", "P1:1")
        self.assertTrue(r["bridges"])
        Hp.add_route(L, r, "페리움 조각")
        self.assertTrue(any(m["id"] == "log_connector" for m in L["machines"]))
        codes = {e["code"] for e in validate_layout(L)["errors"]}
        self.assertNotIn("교차", codes)

    def test_runs(self):
        self.assertEqual(Hp.runs([(5, 6), (5, 7), (5, 8), (6, 8), (7, 8)]),
                         ["(5, 6)부터 남쪽으로 2칸 → (5, 7)", "(5, 8)부터 동쪽으로 3칸 → (7, 8)"])


class ScoreAndHintTest(unittest.TestCase):
    def test_hints_on_broken_layout(self):
        L = copy.deepcopy(BASE)
        L["belts"].append({"id": "x", "item": "페리움 조각", "path": [[5, 6], [5, 7], [5, 8]]})
        res = validate_layout(L)
        by = {e["code"]: e for e in res["errors"]}
        self.assertIn("부품 가공기[P1]", by["끝점 미연결"]["hint"])   # 페리움 조각을 쓰는 설비의 입력 포트를 먼저 고름
        self.assertEqual(by["끝점 미연결"]["cells"], [[5, 8]])
        self.assertTrue(by["전력 미연결"]["hint"])

    def test_score_prefers_compact(self):
        a = validate_layout(build())["score"]
        L = build()
        L["area"] = {"w": 40, "h": 40}
        for m in L["machines"]:
            if m["uid"] == "P1":
                m["x"] += 15
        b = validate_layout(L)["score"]
        self.assertGreater(b["cost"], a["cost"])


class GuideTest(unittest.TestCase):
    def test_steps_and_html(self):
        L = build()
        res = validate_layout(L)
        st = steps(res["_validator"])
        kinds = [s["kind"] for s in st]
        self.assertEqual(kinds[0], "기둥")
        self.assertLess(kinds.index("설비"), kinds.index("벨트"))
        html = guide_html(L, "시험")
        self.assertIn("검증 통과", html)
        self.assertIn('data-k="l:페리움 조각2"', html)

class TestPipeOverBelt(unittest.TestCase):
    def test_route_pipe_through_belt_devices(self):
        """파이프 경로는 벨트 물류 설비 칸과 벨트 브릿지 칸을 지날 수 있고, 벨트 경로는 못 지난다."""
        L = {"region": "무릉", "area": {"w": 9, "h": 3},
             "machines": [{"uid": f"S{y}", "id": "log_splitter", "x": 4, "y": y} for y in range(3)],
             "belts": [], "pipes": [], "poles": []}
        r = Hp.route(L, "0,1", "8,1", "pipe")
        self.assertIn([4, 1], r["path"])
        with self.assertRaises(Hp.HelperError):
            Hp.route(L, "0,1", "8,1", "belt")
        # 벨트 브릿지 칸 위를 지나는 파이프
        L2 = {"region": "무릉", "area": {"w": 9, "h": 9}, "machines": [], "belts": [
            {"id": "a", "item": "페리움 광석", "from": "external", "to": "external", "rate": 1, "path": [[x, 4] for x in range(9)]},
            {"id": "b", "item": "페리움 광석", "from": "external", "to": "external", "rate": 1, "path": [[4, y] for y in range(9)]}],
            "pipes": [], "poles": []}
        L2["machines"].append({"uid": "B", "id": "log_connector", "x": 4, "y": 4})
        r = Hp.route(L2, "4,0", "4,8", "pipe")
        self.assertEqual(r["length"], 9)
        self.assertEqual(r["bridges"], [])


if __name__ == "__main__":
    unittest.main()
