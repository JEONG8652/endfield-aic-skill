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
        self.assertEqual(summary["md_rows"], len(records))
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
        by = {r["source_line"]: r for r in records}
        self.assertEqual(by[511]["env"], "stable")
        self.assertEqual(by[602]["env"], "acid")
        self.assertEqual(by[594]["rules"]["upkeep"], [{"item": "식양 기체", "ppm": 6.0}])
        self.assertTrue(by[594]["rules"]["reversible"])
        self.assertEqual(by[501]["rules"]["fuel_power"], 6400)
        self.assertEqual([(o["item"], o["prob"]) for o in by[603]["outputs"]],
                         [("맑은 기체 휘동", 0.5), ("탁한 기체 휘동", 0.5)])

    def test_regions(self):
        _, regions, *_ = run()
        m = regions["무릉"]["extraction_ppm"]
        self.assertEqual(m["식양 기체"]["ppm"], 360)
        self.assertEqual(m["적동 광석"]["ppm"], 600)
        self.assertEqual(regions["4번 협곡"]["extraction_ppm"]["페리움 광석"]["ppm"], 1080)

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
