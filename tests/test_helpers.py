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

class TestBase(unittest.TestCase):
    """거점(data/bases.json): (a) 부지 크기, (b) 테두리에는 줄만, (c) 4번 협곡 외부 줄은 창고 입출력 라인에서만."""

    CORE = {"valley4_refugee_shelter": ("sp_sub_hub_1", 30), "valley4_protocol_core": ("sp_hub_1", 60),
            "무릉성": ("sp_hub_1", 70)}

    def lay(self, base, **kw):
        L = copy.deepcopy(BASE)
        L.pop("area")
        L["base"] = base
        L.update(kw)
        if base in self.CORE:   # 코어는 뺄 수 없다(재희 님 2026-12-18)
            mid, xy = self.CORE[base]
            L["machines"].append({"uid": "코어", "id": mid, "x": xy, "y": xy})
        return L

    def codes(self, L):
        return [e["code"] for e in validate_layout(L)["errors"]]

    def test_area_and_ring(self):
        L = self.lay("valley4_refugee_shelter")
        self.assertNotIn("부지 초과", self.codes(L))
        L["area"] = {"w": 41, "h": 40}
        self.assertIn("부지 초과", self.codes(L))
        self.assertIn("거점 없음", self.codes(self.lay("없는거점")))
        L = self.lay("valley4_refugee_shelter")
        L["machines"][0]["x"] = -3          # 설비는 테두리에 못 놓음
        self.assertIn("영역 밖", self.codes(L))
        L = self.lay("valley4_refugee_shelter", region="무릉")
        self.assertIn("거점 지역", self.codes(L))

    def test_canyon_edges(self):
        L = self.lay("valley4_refugee_shelter")
        Hp.add_route(L, Hp.route(L, "edge", "F1:0"), "페리움 광석", rate=30)
        Hp.add_route(L, Hp.route(L, "F1:3", "P1:1"), "페리움 조각")
        Hp.add_route(L, Hp.route(L, "P1:4", "edge"), "페리움 부품")
        for p in Hp.poles(L):
            L["poles"].append({"x": p["x"], "y": p["y"]})
        res = validate_layout(L)
        self.assertTrue(res["ok"], res["errors"])
        # 거점 배치의 벨트 edge → 창고 포트(4번 협곡: 테두리 라인 바로 안쪽 y = 0)
        ports = [m for m in L["machines"] if m["id"] in ("loader_1", "unloader_1")]
        self.assertEqual(sorted(m["id"] for m in ports), ["loader_1", "unloader_1"])
        self.assertEqual({m["y"] for m in ports}, {0})
        self.assertFalse([ln for ln in L["belts"] if "from" in ln or "to" in ln])
        self.assertEqual(res["report"]["warehouse"]["in_ppm"], {"페리움 부품": 30})
        # 벨트 외부(external)는 거점 배치에서 오류
        bad = copy.deepcopy(L)
        bad["belts"].append({"id": "t", "item": "페리움 광석", "from": "external", "to": "external", "rate": 1,
                             "path": [[x, 0] for x in range(20, 22)]})
        self.assertIn("창고 포트 없음", self.codes(bad))
        # 라인에 안 붙은 창고 포트
        bad = copy.deepcopy(L)
        next(m for m in bad["machines"] if m["id"] == "unloader_1")["y"] = 1
        self.assertIn("창고 포트 미부착", self.codes(bad))
        # 최종 생산품이 창고로 안 들어가면 오류
        bad = copy.deepcopy(L)
        bad["machines"] = [m for m in bad["machines"] if m["id"] != "loader_1"]
        self.assertIn("창고 미반입", self.codes(bad))
        # 코어는 뺄 수 없음
        bad = copy.deepcopy(L)
        bad["machines"] = [m for m in bad["machines"] if m["uid"] != "코어"]
        self.assertIn("코어 없음", self.codes(bad))
        bad["machines"].append({"uid": "코어", "id": "sp_hub_1", "x": 30, "y": 30})
        self.assertIn("코어 종류", self.codes(bad))
        # 창고 입출력 라인 칸(테두리 북쪽 y=-4..-1)은 지날 수 없음, 다른 테두리는 지날 수 있음
        bad = copy.deepcopy(L)
        used = {m["x"] + i for m in ports for i in range(3)}
        x = next(x for x in range(1, 39) if x not in used)
        bad["belts"].append({"id": "t", "item": "페리움 광석", "path": [[x, 0], [x, -1]]})
        self.assertIn("벨트 부지 밖", self.codes(bad))
        # 벨트는 테두리로도 못 나감(재희 님 2026-12-19, 파이프만 가능)
        ring = copy.deepcopy(L)
        ring["belts"].append({"id": "r", "item": "페리움 광석", "path": [[30, 40], [30, 41]]})
        cs = self.codes(ring)
        self.assertIn("벨트 부지 밖", cs)
        self.assertNotIn("막힌 칸", cs)

    def test_hub_west_and_wuling_free(self):
        L = self.lay("valley4_protocol_core")
        r = Hp.route(L, "edge", "F1:0")
        start = r["path"][0]
        self.assertTrue(start[1] == 1 or start[0] == 1, start)     # 북쪽(y=0) 또는 서쪽(x=0) 포트의 바깥 칸
        self.assertEqual(r["warehouse_port"]["id"], "unloader_1")
        # 무릉: 라인(핵심 장치 + 기초 장치)을 직접 놓고 거기에 포트를 붙인다
        W = self.lay("무릉성", region="무릉")
        with self.assertRaises(Hp.HelperError):
            Hp.route(W, "edge", "F1:0")
        W["machines"] += [{"uid": "핵심", "id": "log_hongs_bus_source", "x": 0, "y": 20},
                          {"uid": "기초", "id": "log_hongs_bus", "x": 4, "y": 20, "rot": 90}]
        Hp.add_route(W, Hp.route(W, "edge", "F1:0"), "페리움 광석", rate=30)
        port = next(m for m in W["machines"] if m["id"] == "unloader_1")
        self.assertNotIn("창고 포트 미부착", self.codes(W))
        self.assertTrue(port["y"] in (19, 24) or port["x"] == 12, port)
        # 핵심 장치에 이어지지 않은 기초 장치, 상한
        bad = copy.deepcopy(W)
        bad["machines"].append({"uid": "기초2", "id": "log_hongs_bus", "x": 40, "y": 40})
        self.assertIn("창고 라인 끊김", self.codes(bad))
        bad = copy.deepcopy(W)
        bad["machines"] += [{"uid": f"핵심{k}", "id": "log_hongs_bus_source", "x": 4 * k, "y": 60} for k in range(2, 4)]
        self.assertIn("대수 상한", self.codes(bad))
        # 무릉 테두리는 10칸(파이프만. 벨트는 테두리로 못 나감, 재희 님 2026-12-19)
        W["pipes"] = [{"id": "x", "item": "청정수", "path": [[x, -10] for x in range(3)]}]
        self.assertNotIn("영역 밖", self.codes(W))
        W["pipes"][0]["path"] = [[x, -11] for x in range(3)]
        self.assertIn("영역 밖", self.codes(W))
        W["pipes"] = []
        W["belts"] = [{"id": "x", "item": "페리움 광석", "path": [[x, -10] for x in range(3)]}]
        self.assertIn("벨트 부지 밖", self.codes(W))

    def test_guide_renders_ring(self):
        L = self.lay("valley4_refugee_shelter")
        html_ = guide_html(L, "t")
        self.assertIn("eef3f8", html_)


if __name__ == "__main__":
    unittest.main()


class TestSplitInsert(unittest.TestCase):
    """분배 도우미(split)와 컨트롤 포트 끼우기(insert) — 재희 님 2026-12-19 "셋 다 해"."""

    @classmethod
    def setUpClass(cls):
        from endfield_factory import layout as L
        lay, _ = L.auto_layout({"region": "무릉", "base": "옛댐", "name": "g",
                                "machines": [{"recipe": "고체-기체 전환기:식양 기체>식양", "count": 2}]})
        lay["machines"] = [m for m in lay["machines"] if not str(m["uid"]).startswith(("자연분배", "자연조절", "브릿지"))]
        lay["pipes"] = []
        cls.base = lay

    def test_split_all_limited(self):
        lay = copy.deepcopy(self.base)
        Hp.split(lay, "자연채취1:0", ["고체-기1-1:1=30", "고체-기1-1:4=6", "고체-기1-2:1=30", "고체-기1-2:4=6"],
                 "식양 기체", 72)
        res = validate_layout(lay)
        self.assertTrue(res["ok"], [e["msg"] for e in res["errors"]])
        self.assertFalse([w for w in res["warnings"] if w["code"] in ("입력 부족", "정체")])
        self.assertEqual(sum(1 for m in lay["machines"] if m["id"] == "pipe_admission"), 4)   # 마지막 갈래도

    def test_split_rest(self):
        lay = copy.deepcopy(self.base)
        # 나머지 갈래는 막지 않으므로 출구가 지점 합(80)을 다 흘려야 한다
        Hp.split(lay, "자연채취1:0", ["고체-기1-1:1=30", "고체-기1-1:4=6", "고체-기1-2:4=6", "고체-기1-2:1"], "식양 기체", 80)
        res = validate_layout(lay)
        self.assertTrue(res["ok"], [e["msg"] for e in res["errors"]])
        self.assertEqual(sum(1 for m in lay["machines"] if m["id"] == "pipe_admission"), 3)
        with self.assertRaises(Hp.HelperError):
            Hp.split(copy.deepcopy(self.base), "자연채취1:0", ["고체-기1-1:1", "고체-기1-2:1"], "식양 기체")

    def test_insert(self):
        lay = copy.deepcopy(self.base)
        res = Hp.route(lay, "자연채취1:0", "고체-기1-1:4", "pipe")
        Hp.add_route(lay, res, "식양 기체", "g", 6)
        r = Hp.insert(lay, "g", 6)
        adm = next(m for m in lay["machines"] if m["uid"] == r["uid"])
        self.assertEqual((adm["id"], adm["rate"]), ("pipe_admission", 6))
        v = Hp._validator(lay)
        a = next(ln for ln in v.lines if ln["id"] == "g")
        b = next(ln for ln in v.lines if ln["id"] == r["tail"])
        self.assertEqual(a["dst"][0].uid, r["uid"])        # 앞 줄은 컨트롤 포트로
        self.assertEqual(b["src"][0].uid, r["uid"])        # 뒤 줄은 컨트롤 포트에서
        self.assertEqual(b["dst"][0].uid, "고체-기1-1")
        with self.assertRaises(Hp.HelperError):
            Hp.insert(lay, "없는줄", 6)
