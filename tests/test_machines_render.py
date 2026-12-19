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

    def test_svg_lines_touch_ports_and_info(self):
        """줄은 포트 면에서 시작·끝나고(1칸 줄도 같은 모양), 설비·줄에 누르면 볼 정보가 붙는다."""
        layout = json.loads((ROOT / "examples/canyon_demo_ok.json").read_text(encoding="utf-8"))
        res = V.validate_layout(layout)
        v = res.pop("_validator")
        s = R.svg(v, res, layout["name"])
        self.assertNotIn("<circle", s)
        self.assertIn('data-info="', s)
        self.assertIn("<script>", s)
        import xml.dom.minidom
        xml.dom.minidom.parseString(s.encode("utf-8"))
        for ln in v.lines:
            if isinstance(ln.get("src"), tuple) and isinstance(ln.get("dst"), tuple):
                pts = R._line_points(ln)
                self.assertEqual(pts[0], R._edge(ln["src"][0].ports[ln["src"][1]]))
                self.assertEqual(pts[-1], R._edge(ln["dst"][0].ports[ln["dst"][1]]))

    def test_svg_conduit_labels(self):
        layout = {"region": "무릉", "machines": [
            {"uid": "입", "id": "udpipe_loader_1", "x": 10, "y": 0, "rot": 0, "link": "청정수1"},
            {"uid": "출", "id": "udpipe_unloader_1", "x": 0, "y": 6, "rot": 0, "link": "청정수1"},
            {"uid": "자", "id": "udpipe_unloader_1", "x": 0, "y": 0, "rot": 0}],
            "belts": [], "pipes": [
            {"id": "a", "item": "청정수", "rate": 30, "path": [[3, 1], [4, 1], [5, 1], [6, 1], [7, 1], [8, 1], [9, 1]]},
            {"id": "b", "item": "청정수", "path": [[3, 7]], "to": "external"}]}
        res = V.validate_layout(layout)
        v = res.pop("_validator")
        s = R.svg(v, res, "암관")
        self.assertIn("암관 청정수1", s)       # 짝 점선 라벨
        self.assertIn("자연채취", s)
        self.assertIn("암관 입구", s)

    def test_output_port_items(self):
        """창고 출력 포트·코어 출력 포트: 꺼내는 품목을 그림(딱지·정보)·건설 순서·안내서에 적는다(양은 정할 수 없어 품목만)."""
        from endfield_factory import guide as G
        layout = json.loads((ROOT / "tests" / "data" / "output_ports.json").read_text(encoding="utf-8"))
        res = V.validate_layout(layout)
        v = res.pop("_validator")
        self.assertTrue(res["ok"], [e["msg"] for e in res["errors"]])
        core = v.placed["코어"]
        outs = R.port_outputs(v, core)
        self.assertEqual([(nm, d) for _, nm, d in outs],
                         [("서쪽 1번", ["오리지늄 광물"]), ("서쪽 2번", ["페리움 광석"])])
        s = R.svg(v, res, "출력 포트")
        self.assertIn(">오리지늄 광물</text>", s)           # 코어 출력 포트 딱지(양은 정할 수 없어 품목만)
        self.assertIn("서쪽 2번 → 페리움 광석", s)           # 누르면 나오는 정보
        self.assertNotIn("페리움 광석 30", s)
        wh = [p for p in v.placed.values() if p.m["id"] == V.WH_OUT]
        self.assertTrue(wh)
        self.assertEqual(R.outputs_text(v, wh[0]), R.port_outputs(v, wh[0])[0][2][0])
        order = {o["uid"]: o for o in R.build_order(v)}
        self.assertIn("꺼냄: 서쪽 1번 → 오리지늄 광물; 서쪽 2번 → 페리움 광석", order["코어"]["extra"])
        steps = {st["k"]: st for st in G.steps(v)}
        self.assertTrue(any("출력 포트 서쪽 1번" in b for b in steps["m:코어"]["body"]))
        self.assertIn(" — ", steps[f"m:{wh[0].uid}"]["title"])

    def test_guide_io_summary(self):
        """안내서 오른쪽 패널: 전체 입력(창고·코어 출력 포트, 외부, 자연채취)과 전체 출력."""
        from endfield_factory import guide as G
        layout = json.loads((ROOT / "tests" / "data" / "output_ports.json").read_text(encoding="utf-8"))
        res = V.validate_layout(layout)
        v = res.pop("_validator")
        io = dict(G.io_summary(v, res))
        self.assertEqual(io["전체 입력"], "오리지늄 광물 90/분, 페리움 광석 60/분")
        self.assertEqual(io["전체 출력"], "중용량 협곡 배터리 6/분")
        html = G.guide_html(layout)
        self.assertIn("<b>전체 입력</b>", html)
        self.assertIn("<b>전체 출력</b>", html)
        nat = {"region": "무릉", "machines": [
            {"uid": "자", "id": "udpipe_unloader_1", "x": 0, "y": 0, "rot": 0}],
            "belts": [], "pipes": [{"id": "a", "item": "청정수", "rate": 30, "path": [[3, 1], [4, 1]], "to": "external"}]}
        res = V.validate_layout(nat)
        v = res.pop("_validator")
        self.assertIn("청정수 30/분(자연채취)", dict(G.io_summary(v, res))["전체 입력"])


if __name__ == "__main__":
    unittest.main()
