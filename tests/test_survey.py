"""Recompute the survey's weights, margins and corrections by other routes."""

import csv
import json
import unittest
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.stats import norm

from survey import build, tabulate as t

HERE = Path(__file__).resolve().parents[1] / "survey"
SAVED = json.loads((HERE / "results.json").read_text(encoding="utf-8"))


class Survey(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = [r for r in t.read() if all(r[k] for k in t.COUNTRY)]
        cls.w = t.rake(cls.rows)

    def test_country_figures_add_up(self):
        adults = 234_564_071
        self.assertEqual(sum(t.COUNTRY["Gender"].values()), adults)
        self.assertAlmostEqual(sum(t.COUNTRY["Age"].values()), adults)
        self.assertEqual(sum(t.COUNTRY["Schooling"].values()), 236_929)

    def test_weights_match_the_country(self):
        for trait, levels in t.COUNTRY.items():
            for level, count in levels.items():
                got = sum(w for w, r in zip(self.w, self.rows) if r[trait] == level) / self.w.sum()
                self.assertAlmostEqual(got, count / sum(levels.values()), places=9)

    def test_weights_match_a_direct_optimizer(self):
        # Raking has the same answer as the smallest change (in relative entropy) that meets every target.
        X, target = [], []
        for trait, levels in t.COUNTRY.items():
            for level, count in list(levels.items())[1:]:
                X.append([float(r[trait] == level) for r in self.rows])
                target.append(count / sum(levels.values()))
        X, target = np.array(X).T, np.array(target)

        def dual(b):
            e = np.exp(X @ b)
            return np.log(e.mean()) - target @ b, (X.T @ e) / e.sum() - target

        b = minimize(dual, np.zeros(X.shape[1]), jac=True, method="BFGS", options={"gtol": 1e-10}).x
        direct = np.exp(X @ b)
        np.testing.assert_allclose(self.w, direct / direct.mean(), rtol=1e-5)

    def test_headline_matches_the_published_story(self):
        # FiveThirtyEight reported 41 percent, before any weighting.
        with (HERE / "answers.csv").open(encoding="utf-8", newline="") as f:
            said = [r["Is itrude to recline your seat on a plane?"] for r in csv.DictReader(f)]
        said = [s for s in said if s]
        self.assertEqual(round(100 * sum(s.startswith("Yes") for s in said) / len(said)), 41)

    def test_margin_matches_resampling(self):
        rng, column = np.random.default_rng(3), t.ASKED["recline"][0]
        keep = np.array([bool(r[column]) for r in self.rows])
        y = np.array([r[column].startswith("Yes") for r in self.rows], float)[keep]
        w = self.w[keep]
        tries = [(lambda i: (w[i] * y[i]).sum() / w[i].sum())(rng.integers(0, len(y), len(y))) for _ in range(3000)]
        self.assertAlmostEqual(t.share(y, w)[1] / np.std(tries), 1, delta=0.05)

    def test_correction_stops_lucky_differences(self):
        rng, fooled, plain = np.random.default_rng(8), 0, 0
        for _ in range(400):
            p = 2 * norm.sf(abs(rng.standard_normal(144)))
            plain += (p < 0.05).any()
            fooled += (t.holm(p) < 0.05).any()
        self.assertGreater(plain / 400, 0.99)
        self.assertLess(fooled / 400, 0.09)
        self.assertEqual(t.holm([0.01, 0.04, 0.03]).round(2).tolist(), [0.03, 0.06, 0.06])

    def test_saved_results_and_page_are_current(self):
        self.assertEqual(json.loads(json.dumps(build.results())), SAVED)
        text = json.dumps(SAVED, separators=(",", ":"))
        self.assertEqual(build.page(text), (HERE / "index.html").read_text(encoding="utf-8"), "run python -m survey.build")


if __name__ == "__main__":
    unittest.main()
