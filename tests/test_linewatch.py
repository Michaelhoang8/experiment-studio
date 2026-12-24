import json
import unittest
from pathlib import Path

import numpy as np

from linewatch import build, core


class LineWatch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.x = core.line_widths()
        cls.means = cls.x.mean((1, 2))

    def test_variation_matches_the_figures_nist_publishes(self):
        got = core.nested(self.x)
        for name, square, part in (("cassette", 4.3932, 0.2645), ("wafer", 0.4253, 0.04997), ("site", 0.1755, 0.1755)):
            self.assertAlmostEqual(got["mean_squares"][name], square, delta=6e-5)
            self.assertAlmostEqual(got["variance"][name], part, delta=6e-5)

    def test_the_split_recovers_known_parts(self):
        rng = np.random.default_rng(2)
        made = rng.normal(0, 2, (4000, 1, 1)) + rng.normal(0, 1, (4000, 3, 1)) + rng.normal(0, 0.5, (4000, 3, 5))
        got = core.nested(made)["variance"]
        for name, true in (("cassette", 4), ("wafer", 1), ("site", 0.25)):
            self.assertAlmostEqual(got[name] / true, 1, delta=0.08)

    def test_stops_on_the_real_line(self):
        self.assertEqual(len(core.textbook(self.x)["stops"]), 15)
        self.assertEqual(len(core.textbook_wafers(self.x)["stops"]), 25)
        self.assertEqual(core.individuals(self.means)["stops"], [26])
        self.assertEqual(core.ewma(self.means)["stops"], [27])

    def test_waits_match_published_tables(self):
        for shift, wait in ((0, 370.4), (0.5, 155.2), (1, 43.9), (2, 6.30)):
            self.assertAlmostEqual(core.wait_shewhart(shift) / wait, 1, delta=0.002)
        # Lucas and Saccucci (1990): weight 0.2, width 2.962.
        for shift, wait in ((0, 500), (1, 10.5), (2, 3.74)):
            self.assertAlmostEqual(core.wait_ewma(shift) / wait, 1, delta=0.01)
        # Champ and Woodall (1987): all four rules together.
        for shift, wait in ((0, 91.75), (1, 9.22)):
            self.assertAlmostEqual(core.wait_rules(shift) / wait, 1, delta=0.03)

    def test_each_run_rule_fires_when_it_should_and_not_before(self):
        def at(points):
            hits = np.flatnonzero(core.run_rules(np.array([points], float))[0])
            return hits[0] if len(hits) else None

        self.assertEqual(at([0, 3.1]), 1)
        self.assertEqual(at([2.1, 0, 2.1]), 2)
        self.assertIsNone(at([2.1, 0, 0, 2.1]))
        self.assertIsNone(at([2.1, -2.1, 0]))
        self.assertEqual(at([1.1, 1.1, 0, 1.1, 1.1]), 4)
        self.assertEqual(at([-0.1] * 8), 7)
        self.assertIsNone(at([0.1] * 7))

    def test_the_low_probe_is_low_every_time(self):
        low = next(p for p in core.probe_bias(core.probe_readings()) if p["probe"] == 2362)
        self.assertEqual(len(low["gaps"]), 10)
        self.assertLess(max(low["gaps"]), 0)
        self.assertLess(low["bias"] / low["error"], -5)

    def test_the_committed_page_is_current(self):
        here = Path(build.__file__).parent
        saved = json.loads((here / "results.json").read_text(encoding="utf-8"))
        fresh = json.loads(json.dumps(build.results()))
        self.assertEqual(saved["charts"]["textbook"]["stops"], fresh["charts"]["textbook"]["stops"])
        for name in saved["waits"]:
            np.testing.assert_allclose(saved["waits"][name], fresh["waits"][name], rtol=0.02)
        self.assertIn(json.dumps(saved["means"], separators=(",", ":")), (here / "index.html").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
