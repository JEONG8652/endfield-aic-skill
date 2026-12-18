"""convert_md.py 회귀 테스트: 누락 0건, 원본 변조 시 검출."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import convert_md  # noqa: E402

RECIPE = convert_md.RECIPE_MD.read_text(encoding="utf-8")
LIMITS = convert_md.LIMIT_MD.read_text(encoding="utf-8")


def run(recipe=RECIPE, limits=LIMITS):
    return convert_md.convert(recipe, limits)


class TestConvert(unittest.TestCase):
    def test_no_missing_rows(self):
        records, _, issues, summary = run()
        self.assertEqual(summary["missing"], [])
        self.assertEqual(summary["extra"], [])
        self.assertEqual(summary["md_rows"], len([r for r in records if "derived" not in r]))
        self.assertEqual([i for i in issues if i.level in ("error", "mismatch")], [])

    def test_ids_unique(self):
        records, *_ = run()
        ids = [r["id"] for r in records]
        self.assertEqual(len(ids), len(set(ids)))

    def test_multi_io_positional(self):
        records, *_ = run()
        r = next(r for r in records if r["id"] == "반응기:양정 폐액+페리움 가루>양정+오염수")
        self.assertEqual(r["inputs"], [{"item": "양정 폐액", "qty": 2.0}, {"item": "페리움 가루", "qty": 1.0}])
        self.assertEqual([o["item"] for o in r["outputs"]], ["양정", "오염수"])
        self.assertEqual(r["rules"]["slots"], {"capacity": 5, "used": 4})

    def test_rules(self):
        records, *_ = run()
        by = {r["id"]: r for r in records}
        self.assertEqual(by["천화로:청정수+카본 조각>식양"]["env"], "stable")
        self.assertEqual(by["기체 반응로:혁동 기체+식양 기체>작동 기체"]["env"], "acid")
        conv = by["고체-기체 전환기:식양>식양 기체"]
        self.assertEqual(conv["rules"]["upkeep"], [{"item": "식양 기체", "ppm": 6.0}])
        self.assertTrue(conv["rules"]["reversible"])
        self.assertEqual(by["포장기(무릉):형식양+고운 오리지늄 가루>고용량 무릉 배터리"]["rules"]["fuel_power"], 6400)
        r = by["기체 반응로:기체 형식양+기체 형동>맑은 기체 휘동+탁한 기체 휘동"]
        self.assertEqual([(o["item"], o["prob"]) for o in r["outputs"]],
                         [("맑은 기체 휘동", 0.5), ("탁한 기체 휘동", 0.5)])

    def test_confirmed_values_2026_12_18(self):
        """재희 님 확인 반영분: 확장 반응기 전력 100, IP 수치 3건, 추가 레시피."""
        records, *_ = run()
        by = {r["id"]: r for r in records}
        self.assertTrue(all(r["power"] == 100.0 for r in records if r["machine"] == "확장 반응기"))
        self.assertIn("재배기(액체):금초 씨앗+청정수>금초", by)
        self.assertEqual(by["포장기(무릉):명형 적동 부품+명형 식양>적동 명양 부품"]["outputs"][0]["qty"], 5.0)
        self.assertEqual(by["고체-기체 전환기:혁동 조각>혁동 기체"]["outputs"][0]["qty"], 2.0)
        self.assertIn("오염수 처리기:탁한 기체 휘동>-", by)
        self.assertIn("충진기(기체):작동 기체+적동 내압 캔>적동 내압 캔(작동 기체 담기 완료)", by)
        self.assertIn("분해기:혁동 병(적동 용액 담기 완료)>적동 용액+혁동 병", by)

    def test_reverse_generated(self):
        records, _, _, summary = run()
        by = {r["id"]: r for r in records}
        rev = by["고체-기체 전환기:혁동 기체>혁동 조각"]
        self.assertEqual(rev["inputs"], [{"item": "혁동 기체", "qty": 2.0}])
        self.assertEqual(rev["outputs"], [{"item": "혁동 조각", "qty": 1.0}])
        self.assertEqual(rev["derived"]["rule"], "reverse")
        self.assertEqual(rev["rules"]["upkeep"], [{"item": "식양 기체", "ppm": 6.0}])
        self.assertEqual(summary["derived"], 14)

    def test_regions(self):
        _, regions, *_ = run()
        m = regions["무릉"]["extraction_ppm"]
        self.assertEqual(m["식양 기체"]["ppm"], 360)
        self.assertEqual(m["적동 광석"]["ppm"], 600)
        self.assertEqual(regions["4번 협곡"]["extraction_ppm"]["페리움 광석"]["ppm"], 1080)
        self.assertIn("청정수", regions["무릉"]["unlimited"])
        self.assertNotIn("unlimited", regions["4번 협곡"])

    def test_detects_rate_mismatch(self):
        bad = RECIPE.replace("| 오리지늄 광물 | 1.0 | 오리고 크러스트 | 1.0 | 2.0 | 1 | 0.5 | 30 |",
                             "| 오리지늄 광물 | 1.0 | 오리고 크러스트 | 1.0 | 2.0 | 1 | 0.5 | 31 |")
        self.assertNotEqual(bad, RECIPE)
        _, _, issues, _ = run(recipe=bad)
        self.assertTrue(any(i.level == "mismatch" and "31" in i.msg for i in issues))

    def test_detects_qty_count_mismatch(self):
        bad = RECIPE.replace("| 적동 광석 & 청정수 | 1.0 & 1.0 |", "| 적동 광석 & 청정수 | 1.0 |")
        self.assertNotEqual(bad, RECIPE)
        _, _, issues, _ = run(recipe=bad)
        self.assertTrue(any(i.level == "error" for i in issues))


if __name__ == "__main__":
    unittest.main()
