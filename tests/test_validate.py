import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from endfield_factory import data as D, validate as V  # noqa: E402

RECIPES, REGIONS = D.load()
MACHINES = V.load_machines()


def run(layout):
    return V.Validator(layout, MACHINES, RECIPES, REGIONS).run()


def codes(res):
    return {e["code"] for e in res["errors"]}


def spawner(uid, x, y, rot, mode):
    return {"uid": uid, "id": "magic_spawner_1", "x": x, "y": y, "rot": rot, "mode": mode}


class TestGeometry(unittest.TestCase):
    def test_spawner_rot180_matches_source(self):
        # 원본: 식양 기체 입력 포트를 남쪽으로 볼 때 서쪽에 5×5 영역(IP 기준 설비와 4칸 간격)
        p = V.place("M", MACHINES["magic_spawner_1"], {"x": 10, "y": 0, "rot": 180})
        self.assertEqual(p.ports[0]["face"], "S")
        self.assertEqual(p.ranges[0]["rect"], (1, 0, 5, 5))

    def test_split_forge_rot180_west_and_north(self):
        p = V.place("M", MACHINES["magic_spawner_2"], {"x": 10, "y": 10, "rot": 180})
        self.assertEqual(p.ports[0]["face"], "S")
        self.assertEqual(sorted(r["rect"] for r in p.ranges), [(1, 10, 5, 5), (10, 1, 5, 5)])

    def test_rot90_footprint_and_ports(self):
        p = V.place("T", MACHINES["tools_asm_mc_1"], {"x": 0, "y": 0, "rot": 90})
        self.assertEqual((p.w, p.h), (4, 6))
        self.assertEqual({q["face"] for q in p.ports if q["dir"] == "input"}, {"E"})


class TestDemo(unittest.TestCase):
    def test_ok(self):
        res = run(json.loads((ROOT / "examples/canyon_demo_ok.json").read_text(encoding="utf-8")))
        self.assertTrue(res["ok"], res["errors"])
        flows = {r["id"]: r["ppm"] for r in res["report"]["lines"]}
        self.assertAlmostEqual(flows["분기 서"], 15.0)
        self.assertAlmostEqual(flows["부품 반출"], 30.0)

    def test_fail(self):
        res = run(json.loads((ROOT / "examples/canyon_demo_fail.json").read_text(encoding="utf-8")))
        self.assertFalse(res["ok"])
        self.assertTrue({"교차", "전력 미연결", "품목 불일치", "미연결 입력"} <= codes(res), codes(res))


class TestRules(unittest.TestCase):
    def base(self, region="4번 협곡"):
        return {"region": region, "area": {"w": 60, "h": 60}, "machines": [], "belts": [], "pipes": [], "poles": []}

    def test_belt_over_capacity(self):
        L = self.base()
        L["machines"] = [{"uid": "F", "id": "furnance_1", "x": 0, "y": 1, "recipe": "정련로:페리움 광석>페리움 조각"}]
        L["belts"] = [{"item": "페리움 광석", "from": "external", "rate": 45, "path": [[1, 0]]},
                      {"item": "페리움 조각", "to": "external", "path": [[1, 4]]}]
        L["poles"] = [{"x": 4, "y": 0}]
        res = run(L)
        self.assertIn("처리량 초과", codes(res))

    def test_belt_and_pipe_may_overlap(self):
        # 재희 님 확인(2026-12-18): 벨트와 파이프는 같은 칸에 겹칠 수 있음. 파이프 분류기·합류기는 다리가 있어 안 됨
        L = self.base("무릉")
        L["belts"] = [{"id": "b", "item": "페리움 광석", "from": "external", "to": "external", "rate": 1,
                       "path": [[x, 5] for x in range(0, 10)]}]
        L["pipes"] = [{"id": "p", "item": "청정수", "from": "external", "to": "external", "rate": 1,
                       "path": [[5, y] for y in range(0, 10)]}]
        self.assertNotIn("교차", codes(run(L)))
        L["machines"] = [{"uid": "S", "id": "pipe_splitter", "x": 2, "y": 5}]
        L["pipes"] = []
        self.assertIn("겹침", codes(run(L)))

    def test_pipe_over_any_belt_cell(self):
        # 재희 님 확인(2026-12-18): 파이프는 벨트 칸 전부(분배기·합류기·브릿지·컨트롤 포트) 위로 지날 수 있음
        L = self.base("무릉")
        pipe = [{"id": "p", "item": "청정수", "from": "external", "to": "external", "rate": 1,
                 "path": [[5, y] for y in range(0, 10)]}]
        for mid in ("log_splitter", "log_converger", "log_admission"):
            L["machines"] = [{"uid": "S", "id": mid, "x": 5, "y": 3}]
            L["pipes"] = pipe
            cs = codes(run(L))
            self.assertNotIn("겹침", cs, mid)
        # 벨트 브릿지 칸: 벨트 두 줄이 직각 교차하고 파이프도 지남
        L["machines"] = [{"uid": "B", "id": "log_connector", "x": 5, "y": 5}]
        L["belts"] = [{"id": "a", "item": "페리움 광석", "from": "external", "to": "external", "rate": 1,
                       "path": [[x, 5] for x in range(0, 10)]},
                      {"id": "b", "item": "페리움 광석", "from": "external", "to": "external", "rate": 1,
                       "path": [[5, y] for y in range(0, 10)]}]
        L["pipes"] = [{"id": "p", "item": "청정수", "from": "external", "to": "external", "rate": 1,
                       "path": [[x, 5] for x in range(0, 10)]}]
        cs = codes(run(L))
        self.assertNotIn("브릿지 종류", cs)
        self.assertNotIn("교차", cs)
        # 반대(벨트가 파이프 브릿지 칸을 지남)는 안 됨(재희 님 확인 2026-12-18)
        L["machines"] = [{"uid": "B", "id": "pipe_connector", "x": 5, "y": 5}]
        L["belts"] = [L["belts"][0]]
        L["pipes"] = [{"id": "p", "item": "청정수", "from": "external", "to": "external", "rate": 1,
                       "path": [[x, 5] for x in range(0, 10)]},
                      {"id": "q", "item": "청정수", "from": "external", "to": "external", "rate": 1,
                       "path": [[5, y] for y in range(0, 10)]}]
        self.assertIn("브릿지 종류", codes(run(L)))

    def test_same_lane_still_needs_bridge(self):
        L = self.base()
        L["belts"] = [{"id": "a", "item": "페리움 광석", "from": "external", "to": "external", "rate": 1,
                       "path": [[x, 5] for x in range(0, 10)]},
                      {"id": "b", "item": "페리움 광석", "from": "external", "to": "external", "rate": 1,
                       "path": [[5, y] for y in range(0, 10)]}]
        self.assertIn("교차", codes(run(L)))

    def test_stacking(self):
        L = self.base("무릉")
        # rot180 영역 = 설비 x − 9, rot0 영역 = 설비 x + 9, rot270 영역 = 설비 y − 9 (같은 5×5 를 여러 방향에서 겹침)
        L["machines"] = [spawner("A", 10, 0, 180, "ming"), spawner("B", 10, 5, 180, "ming")]
        res = run(L)
        zones = res["report"]["zones"]
        self.assertEqual(len(zones), 2)  # 다른 y → 다른 영역(부분 중첩 아님: y 0..4 / 5..9)
        L["machines"] = [spawner("A", 10, 0, 180, "ming"), spawner("B", 10, 2, 180, "ming")]
        self.assertIn("부분 중첩", codes(run(L)))
        L["machines"] = [spawner("A", 10, 0, 180, "ming"), spawner("B", -8, 0, 0, "hui")]
        res = run(L)
        z = res["report"]["zones"][0]
        self.assertEqual((z["kind"], z["level"]), ("heng", 1))
        L["machines"] = [spawner("A", 10, 0, 180, "ming"), spawner("B", -8, 0, 0, "hui"),
                         {"uid": "C", "id": "magic_spawner_1", "x": 1, "y": 9, "rot": 270, "mode": "ming"}]
        res = run(L)
        self.assertIn("형 영역 불균형", codes(res), [z for z in res["report"]["zones"]])
        self.assertIn("환경 기체 부족", codes(res))

    def test_env_zone_and_overlap(self):
        L = self.base("무릉")
        L["machines"] = [
            {"uid": "V1", "id": "vaporizer_1", "x": 10, "y": 10, "gas": "비활성 기체"},
            {"uid": "V2", "id": "vaporizer_1", "x": 18, "y": 10, "gas": "산성 기체"},
            {"uid": "X", "id": "xiranite_oven_1", "x": 30, "y": 30, "recipe": "천화로:청정수+카본 조각>식양"},
        ]
        c = codes(run(L))
        self.assertIn("환경 겹침", c)
        self.assertIn("환경 밖", c)

    def test_zone_waste(self):
        """명회로 영역 낭비(재희 님 2026-12-19 칸 단위): 변환 대상 벨트가 지나지 않는 칸 × 2."""
        L = self.base("무릉")
        L["machines"] = [spawner("A", 10, 0, 180, "ming")]          # 영역 (1, 0, 5, 5)
        res = run(L)
        self.assertEqual(res["report"]["score"]["parts"]["zone_waste"], 25)
        L["belts"] = [{"id": "s", "item": "식양", "from": "external", "to": "external",
                       "path": [[x, 2] for x in range(0, 7)]}]
        self.assertEqual(run(L)["report"]["score"]["parts"]["zone_waste"], 20)
        L["machines"].append(spawner("B", 10, 0, 180, "ming"))      # 겹쳐 쌓은 영역은 하나로
        self.assertEqual(run(L)["report"]["score"]["parts"]["zone_waste"], 20)
        L["belts"][0]["item"] = "카본 조각"                           # 변환 대상이 아니면 낭비
        self.assertEqual(run(L)["report"]["score"]["parts"]["zone_waste"], 25)

    def test_wuling_only_machine(self):
        L = self.base("4번 협곡")
        L["machines"] = [spawner("A", 10, 0, 0, "ming")]
        self.assertIn("지역 설비", codes(run(L)))

    def test_extraction_limit(self):
        L = self.base("4번 협곡")
        rid = "전동 채굴기 II:자수정 광석 광산 지점>자수정 광석"
        L["machines"] = [{"uid": f"M{k}", "id": "miner_3", "x": 4 * k, "y": 0, "recipe": rid} for k in range(13)]
        res = run(L)
        self.assertIn("채취 상한", codes(res))  # 20 PPM × 13 = 260 > 240

    def test_oven_count(self):
        L = self.base("무릉")
        L["area"] = {"w": 100, "h": 100}
        L["machines"] = [{"uid": f"X{k}", "id": "xiranite_oven_1", "x": 6 * (k % 16), "y": 6 * (k // 16),
                          "recipe": "천화로:청정수+카본 조각>식양"} for k in range(17)]
        self.assertIn("대수 상한", codes(run(L)))

class TestPurifierNode(unittest.TestCase):
    """정수 노드: 무릉성 바깥 고정 시설(재희 님 확인 2026-12-18). 부지에 놓지 않고 암관 입구/출구 link 로 잇는다."""

    def lay(self, rate=300):
        return {"region": "무릉", "base": "무릉성",
                "machines": [{"uid": "코어", "id": "sp_hub_1", "x": 70, "y": 70},
                             {"uid": "I", "id": "udpipe_loader_1", "x": 10, "y": 10, "link": "정수 노드"},
                             {"uid": "O", "id": "udpipe_unloader_1", "x": 20, "y": 10, "link": "정수 노드"}],
                "belts": [],
                "pipes": [{"id": "in", "item": "오염수", "from": "external", "rate": rate, "path": [[8, 11], [9, 11]]},
                          {"id": "out", "item": "양정 폐액", "to": "external", "path": [[23, 11], [24, 11]]}],
                "poles": []}

    def test_node_conduit_inside(self):
        """정수 노드 암관은 부지 안에만(재희 님 2026-12-19). 다른 암관은 테두리면 점수 50."""
        L = self.lay(120)
        L["machines"][1] = dict(L["machines"][1], y=-5)
        L["pipes"][0] = dict(L["pipes"][0], path=[[8, -4], [9, -4]])
        self.assertIn("영역 밖", codes(run(L)))

    def test_ok_and_flow(self):
        res = run(self.lay(120))
        self.assertTrue(res["ok"], res["errors"])
        node = res["report"]["purifier_node"]
        self.assertAlmostEqual(node["in_ppm"], 120)   # 파이프 한 줄 120 PPM
        self.assertAlmostEqual(node["out_ppm"], 4)
        self.assertNotIn("정수 노드 거점", [w["code"] for w in res["warnings"]])

    def test_rules(self):
        L = self.lay()
        L["machines"].append({"uid": "N", "id": "water_purifier_node_1", "x": 0, "y": 30})
        self.assertIn("정수 노드 배치", codes(run(L)))
        L = self.lay()
        L["pipes"][1]["item"] = "청정수"
        self.assertIn("품목 불일치", codes(run(L)))
        L = self.lay()
        L["pipes"] = L["pipes"][:1]
        self.assertIn("미연결 출력", codes(run(L)))
        L = self.lay()
        L["machines"] += [{"uid": f"I{k}", "id": "udpipe_loader_2", "x": 30, "y": 10 + 6 * k, "link": "정수 노드"} for k in range(2)]
        self.assertIn("정수 노드 포트", codes(run(L)))
        L = self.lay()
        L["base"] = "수돈"
        self.assertIn("정수 노드 거점", codes(run(L)))   # 무릉성 전용
        # 재희 님 구성: 다중 암관 입구 1(포트 2) + 암관 입구 1 + 암관 출구 1 → 입력 3·출력 1 상한 안
        L = self.lay()
        L["machines"].append({"uid": "I2", "id": "udpipe_loader_2", "x": 10, "y": 20, "link": "정수 노드"})
        self.assertNotIn("정수 노드 포트", codes(run(L)))
        # 정수 노드 암관은 부지 안, 양수기·다른 암관은 테두리 가능
        L = self.lay()
        L["machines"][0]["y"] = -5
        L["pipes"][0]["path"] = [[8, -4], [9, -4]]
        self.assertIn("영역 밖", codes(run(L)))

    def test_ring_machines(self):
        base = {"region": "무릉", "base": "무릉성", "belts": [], "pipes": [], "poles": []}
        for mid in ("gas_pump_1", "liquid_cleaner_1", "liquid_storager_1", "gas_storager_1",
                    "pipe_splitter", "pipe_converger", "pipe_admission", "water_pump_1"):
            L = dict(base, machines=[{"uid": "A", "id": mid, "x": 2, "y": -6}])
            self.assertNotIn("영역 밖", codes(run(L)), mid)
        for mid in ("log_splitter", "log_converger", "log_connector", "log_admission"):    # 벨트용 설비는 부지 안에만
            L = dict(base, machines=[{"uid": "A", "id": mid, "x": 2, "y": -6}])
            self.assertIn("영역 밖", codes(run(L)), mid)
        L = dict(base, machines=[{"uid": "A", "id": "furnance_1", "x": 2, "y": -6}])
        self.assertIn("영역 밖", codes(run(L)))
        # 테두리 설비는 전력 범위를 보지 않음(소비 전력은 수지에 포함)
        L = dict(base, machines=[{"uid": "A", "id": "water_pump_1", "x": 2, "y": -8}])
        res = run(L)
        self.assertEqual(res["report"]["score"]["parts"]["ring"], 1)   # 부득이할 때만 밖에: 감점 30
        self.assertNotIn("전력 미연결", codes(res))
        self.assertEqual(res["report"]["power"]["ring_unchecked"], ["A"])
        L = dict(base, machines=[{"uid": "A", "id": "liquid_cleaner_1", "x": 2, "y": 30}])
        self.assertIn("전력 미연결", codes(run(L)))
        # 양수기·산성 양수기·기체 수집기는 부지 안 금지(IP InnerRingNotAllowed, 재희 님 2026-12-19)
        for mid in ("water_pump_1", "water_pump_acid_2", "gas_pump_1"):
            for y in (30, -1):
                L = dict(base, machines=[{"uid": "A", "id": mid, "x": 2, "y": y}])
                self.assertIn("부지 안 금지", codes(run(L)), (mid, y))
        # 부지 경계에 걸친 설비: 경고 + 감점, 전력은 엄격히 검사
        L = dict(base, machines=[{"uid": "A", "id": "liquid_cleaner_1", "x": 2, "y": -1}])
        res = run(L)
        self.assertIn("부지 경계 걸침", {w["code"] for w in res["warnings"]})
        self.assertIn("전력 미연결", codes(res))
        self.assertEqual(res["report"]["score"]["parts"]["straddle"], 1)

    def test_in_base_conduit_pair(self):
        L = {"region": "무릉", "base": "무릉성",
             "machines": [{"uid": "I", "id": "udpipe_loader_1", "x": 10, "y": 5, "link": "청정수1"},
                          {"uid": "O", "id": "udpipe_unloader_2", "x": 60, "y": 10, "link": "청정수1"},
                          {"uid": "코어", "id": "sp_hub_1", "x": 70, "y": 70}],
             "belts": [],
             "pipes": [{"id": "a", "item": "청정수", "from": "external", "rate": 100, "path": [[8, 6], [9, 6]]},
                       {"id": "b", "item": "청정수", "to": "external", "path": [[63, 11], [64, 11]]},
                       {"id": "c", "item": "청정수", "to": "external", "path": [[63, 13], [64, 13]]}],
             "poles": []}
        res = run(L)
        self.assertTrue(res["ok"], res["errors"])
        rows = {r["id"]: r["ppm"] for r in res["report"]["lines"]}
        self.assertAlmostEqual(rows["b"], 50)
        self.assertAlmostEqual(rows["c"], 50)
        over = dict(L, pipes=[dict(L["pipes"][0], rate=120),
                              {"id": "d", "item": "청정수", "from": "external", "rate": 60, "path": [[8, 8], [9, 8]]}] + L["pipes"][1:])
        over["machines"] = [dict(L["machines"][0], id="udpipe_loader_2"), L["machines"][1], L["machines"][2]]
        self.assertNotIn("암관 처리량", codes(run(over)))      # 입구 2·출구 2 → 240
        over["machines"] = [dict(L["machines"][0], id="udpipe_loader_2"), dict(L["machines"][1], id="udpipe_unloader_1"),
                            L["machines"][2]]
        over["pipes"] = over["pipes"][:3]
        self.assertIn("암관 처리량", codes(run(over)))         # 출구 1포트 → 120 < 180
        bad = dict(L, machines=L["machines"][:1])
        self.assertIn("암관 짝 없음", codes(run(bad)))
        nolink = dict(L, machines=[{**L["machines"][0], "link": None}, L["machines"][1]])
        self.assertIn("암관 짝 없음", codes(run(nolink)))
        # 테두리 암관도 가능하지만 설비당 점수 50(재희 님 2026-12-19)
        ring = dict(L, machines=[{**L["machines"][0], "y": -5}] + L["machines"][1:],
                    pipes=[dict(L["pipes"][0], path=[[8, -4], [9, -4]])] + L["pipes"][1:])
        res = run(ring)
        self.assertTrue(res["ok"], res["errors"])
        self.assertEqual(res["report"]["score"]["parts"]["ring_conduit"], 1)
        self.assertEqual(res["report"]["score"]["parts"]["ring"], 0)

    def test_natural_outlet(self):
        """자연채취: 바깥 입구 없이 부지 안 암관 출구만(link 없음). 지역 채취 상한에 들어감."""
        L = {"region": "무릉", "base": "옛댐",      # 식양 기체 채취 묶음 80·70
             "machines": [{"uid": "O", "id": "udpipe_unloader_1", "x": 10, "y": 10},
                          {"uid": "코어", "id": "sp_sub_hub_1", "x": 50, "y": 50}],
             "belts": [], "poles": [],
             "pipes": [{"id": "g", "item": "식양 기체", "rate": 60, "to": "external", "path": [[13, 11], [14, 11]]}]}
        res = run(L)
        self.assertTrue(res["ok"], res["errors"])
        ext = {r["item"]: r["ppm"] for r in res["report"]["extraction"]}
        self.assertAlmostEqual(ext["식양 기체"], 60)
        bad = dict(L, machines=L["machines"] + [{"uid": f"O{k}", "id": "udpipe_unloader_1", "x": 10, "y": 10 + 5 * k} for k in (1, 2)],
                   pipes=[{"id": f"g{k}", "item": "식양 기체", "rate": 120, "to": "external",
                           "path": [[13, 11 + 5 * k], [14, 11 + 5 * k]]} for k in range(3)])
        self.assertIn("거점 채취 상한", codes(run(bad)))     # 360 > 옛댐 150
        bad = dict(L, pipes=[dict(L["pipes"][0], item="청정수", rate=60), ])
        self.assertTrue(run(bad)["ok"])               # 청정수도 자연채취
        bad = dict(L, pipes=[dict(L["pipes"][0], item="오염수")])
        self.assertIn("자연채취 품목 아님", codes(run(bad)))
        norate = dict(L, pipes=[{k: v for k, v in L["pipes"][0].items() if k != "rate"}])
        self.assertIn("자연채취 양", {w["code"] for w in run(norate)["warnings"]})
        # 거점 배치에서 자연채취 자원을 외부 파이프로 들이면 경고
        ext_l = dict(L, machines=L["machines"][1:], pipes=[{"id": "g", "item": "식양 기체", "from": "external", "rate": 6,
                                                           "to": "external", "path": [[13, 11], [14, 11]]}])
        self.assertIn("자연채취는 암관으로", {w["code"] for w in run(ext_l)["warnings"]})

    def test_natural_excess(self):
        """자연채취 출구는 최소로(재희 님 2026-12-19). 기체 필요 출구 = ceil(합계/120), 거점 채취 지점 수(data/bases.json
        natural_gas, 옛댐 식양 기체 고농도 5 · 저농도 5 = 150 PPM)를 넘으면 오류. 넘는 출구는 경고 + 출구당 50점.
        액체는 ceil(합계/120)과 ceil(받는 설비/4)."""
        def lay(rates, item="식양 기체", base="옛댐"):
            return {"region": "무릉", "base": base,
                    "machines": [{"uid": f"O{k}", "id": "udpipe_unloader_1", "x": 10, "y": 10 + 5 * k} for k in range(len(rates))]
                    + [{"uid": "코어", "id": "sp_hub_1" if base == "무릉성" else "sp_sub_hub_1", "x": 50, "y": 50}],
                    "belts": [], "poles": [],
                    "pipes": [{"id": f"g{k}", "item": item, "rate": r, "to": "external",
                               "path": [[13, 11 + 5 * k], [14, 11 + 5 * k]]} for k, r in enumerate(rates)]}
        res = run(lay([30]))
        self.assertTrue(res["ok"], res["errors"])
        self.assertNotIn("자연채취 출구 과다", {w["code"] for w in res["warnings"]})
        self.assertEqual(res["report"]["score"]["parts"]["natural_excess"], 0)
        res = run(lay([30, 30]))                # 60 PPM 은 출구 하나로 충분
        self.assertTrue(res["ok"], res["errors"])
        self.assertIn("자연채취 출구 과다", {w["code"] for w in res["warnings"]})
        self.assertEqual(res["report"]["score"]["parts"]["natural_excess"], 1)
        self.assertIn("natural_excess", res["report"]["score"]["points"])
        res = run(lay([100, 50]))               # 150 PPM → 출구 2개(지점은 재희 님이 합침)
        self.assertTrue(res["ok"], res["errors"])
        self.assertEqual(res["report"]["score"]["parts"]["natural_excess"], 0)
        self.assertIn("거점 채취 상한", codes(run(lay([100, 60]))))     # 160 > 150
        self.assertIn("채취 지점 초과", codes(run(lay([10] * 11))))     # 지점 10곳에 출구 11개
        self.assertEqual(V.gas_supply(72, 5, 5), 80)
        self.assertEqual(V.gas_supply(30, 5, 5), 30)
        self.assertEqual(V.gas_supply(30, 4, 0), 40)
        self.assertIsNone(V.gas_supply(90, 4, 0))
        self.assertIn("거점 채취 지점 없음", codes(run(lay([30], base="무릉성"))))
        self.assertTrue(run(lay([80], item="비활성 기체", base="무릉성"))["ok"])
        res = run(lay([30, 30], item="청정수"))  # 액체도 받는 설비가 없으면 1개로 충분
        self.assertEqual(res["report"]["score"]["parts"]["natural_excess"], 1)

    def test_belt_rules(self):
        """벨트는 부지 밖(테두리 포함) 금지, 파이프 컨트롤 포트 밑은 지날 수 있음(재희 님 2026-12-19)."""
        L = {"region": "무릉", "base": "무릉성", "pipes": [], "poles": [],
             "machines": [{"uid": "코어", "id": "sp_hub_1", "x": 60, "y": 60},
                          {"uid": "P", "id": "pipe_admission", "x": 10, "y": 10, "rate": 6}],
             "belts": [{"id": "b", "item": "적동 광석", "path": [[9, 10], [10, 10], [11, 10]]}]}
        cs = codes(run(L))
        self.assertNotIn("겹침", cs)
        L["machines"][1]["id"] = "pipe_splitter"
        self.assertIn("겹침", codes(run(L)))
        L["machines"] = L["machines"][:1]
        L["belts"] = [{"id": "b", "item": "적동 광석", "path": [[3, 0], [3, -1]]}]
        self.assertIn("벨트 부지 밖", codes(run(L)))
        L["belts"] = []
        L["pipes"] = [{"id": "p", "item": "청정수", "path": [[3, 0], [3, -1]]}]
        self.assertNotIn("영역 밖", codes(run(L)))

    def test_splitter_water_filling(self):
        """분류기: 컨트롤 포트로 막힌 줄의 남는 몫은 다른 줄로(120 → 6, 54, 60)."""
        V_ = V.Validator({"machines": [], "belts": [], "pipes": [], "poles": []}, MACHINES, RECIPES, REGIONS)
        self.assertEqual(sorted(V_._fill(120.0, [6.0, 54.0, float("inf")])), [6.0, 54.0, 60.0])
        self.assertEqual(sorted(V_._fill(120.0, [float("inf")] * 3)), [40.0, 40.0, 40.0])
        self.assertEqual(sorted(V_._fill(30.0, [6.0, float("inf")])), [6.0, 24.0])


class TestWarehouse(unittest.TestCase):
    """창고·코어(재희 님 2026-12-18): 코어는 뺄 수 없음, 최종 생산품은 창고로, 창고 포트는 라인에 붙임, 프로토콜 저장함."""

    def lay(self):
        return {"region": "4번 협곡", "base": "valley4_refugee_shelter", "targets": {"페리움 조각": 30},
                "machines": [{"uid": "코어", "id": "sp_sub_hub_1", "x": 20, "y": 20},
                             {"uid": "U", "id": "unloader_1", "x": 4, "y": 0},
                             {"uid": "F", "id": "furnance_1", "x": 4, "y": 4, "recipe": "정련로:페리움 광석>페리움 조각"},
                             {"uid": "S", "id": "storager_1", "x": 4, "y": 10}],
                "belts": [{"id": "a", "item": "페리움 광석", "rate": 30, "path": [[5, 1], [5, 2], [5, 3]]},
                          {"id": "b", "item": "페리움 조각", "path": [[5, 7], [5, 8], [5, 9]]}],
                "pipes": [], "poles": [{"x": 8, "y": 7}]}

    def test_stash_and_ports(self):
        res = run(self.lay())
        self.assertTrue(res["ok"], res["errors"])
        self.assertEqual(res["report"]["warehouse"], {"in_ppm": {"페리움 조각": 30.0}, "out_ppm": {"페리움 광석": 30.0}})
        # 코어 입력 포트로도 창고에 넣을 수 있음(북쪽 입력 7개)
        L = self.lay()
        L["machines"] = [m for m in L["machines"] if m["uid"] != "S"]
        L["machines"][0].update(x=1, y=10)
        L["belts"][1]["path"] = [[5, 7], [5, 8], [5, 9]]
        self.assertTrue(run(L)["ok"], run(L)["errors"])
        # 저장함 전력 미연결(창고로 보내려면 전력 필요)
        L = self.lay()
        L["poles"] = []
        self.assertIn("전력 미연결", codes(run(L)))
        # 저장함에 여러 품목 → 경고
        L = self.lay()
        L["machines"].append({"uid": "U2", "id": "unloader_1", "x": 0, "y": 0})
        L["belts"].append({"id": "c", "item": "오리지늄 광물", "rate": 5,
                           "path": [[1, y] for y in range(1, 10)] + [[2, 9], [3, 9], [4, 9]]})
        res = run(L)
        self.assertIn("저장함 품목 여러 개", {w["code"] for w in res["warnings"]})

    def test_stash_buffer_passthrough(self):
        L = self.lay()
        L["targets"] = {}
        L["machines"].append({"uid": "S2", "id": "storager_1", "x": 10, "y": 10})
        L["belts"].append({"id": "o", "item": "페리움 조각", "path": [[5, 13], [5, 14], [6, 14], [7, 14], [8, 14], [9, 14], [10, 14], [11, 14],
                                                                    [11, 13], [11, 12], [11, 11], [11, 10], [11, 9]]})
        res = run(L)
        rows = {r["id"]: r["ppm"] for r in res["report"]["lines"]}
        self.assertAlmostEqual(rows["o"], 30)            # 버퍼 저장함: 받은 만큼 내보냄
        self.assertEqual(res["report"]["warehouse"]["in_ppm"], {"페리움 조각": 30.0})   # 두 번째 저장함이 창고로


if __name__ == "__main__":
    unittest.main()
