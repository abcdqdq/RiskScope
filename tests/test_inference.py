"""Independent identities for the risk estimators and uncertainty calculation."""
import json
import unittest

import numpy as np
import pandas as pd

import inference as inf


class InferenceTests(unittest.TestCase):
    def test_tail_rounding(self):
        x = np.array([-0.12, -0.06, 0.0] + [0.02] * 18)
        self.assertAlmostEqual(inf._risks(x[:20])[1], 0.12)
        self.assertAlmostEqual(inf._risks(x)[1], 0.09)
        self.assertAlmostEqual(inf._risks(x)[0], pd.Series(x).std() * 252 ** 0.5)

    def test_order_in_each_block(self):
        i = inf._draw_indices(29, 6, np.random.default_rng(0))
        self.assertEqual(len(i), 29)
        for j in range(0, len(i), 6):
            self.assertTrue(np.all(np.diff(i[j:j+6]) % 29 == 1))

    def test_relative_risk_does_not_follow_absolute_risk(self):
        rng = np.random.default_rng(13)
        idx = pd.bdate_range("2000-01-01", "2002-12-31")
        df = pd.DataFrame(rng.normal(0, 0.01, (len(idx), len(inf.FIELDS))),
                          index=idx, columns=inf.FIELDS)
        df.vix_lag = np.resize([14.99, 15, 25], len(idx))
        df.loc[df.vix_lag == 25, "a"] *= 3
        df.b = 2 * df.a
        result = inf.run(df, draws=20)
        json.dumps(result, allow_nan=False)
        m = result["main"]
        self.assertEqual(m["low"]["n"], (df.vix_lag == 14.99).sum())
        self.assertEqual(m["high"]["n"], (df.vix_lag == 25).sum())
        self.assertGreater(m["vol"]["estimate"], 0)
        self.assertAlmostEqual(m["cagr"]["a"], (1 + df.a).prod() ** (1 / 3) - 1)
        self.assertEqual(m["ratio"]["ci"], [1, 1])

    def test_hac_against_explicit_bartlett_matrix(self):
        rng = np.random.default_rng(97)
        x = np.column_stack((np.ones(40), rng.normal(size=40)))
        y = rng.normal(size=40)
        beta, se = inf._hac(x, y, lag=4)
        p = np.linalg.pinv(x)
        e = y - x @ (p @ y)
        i = np.arange(len(x))
        weights = np.maximum(0, 1 - np.abs(i[:, None] - i) / 5)
        expected = (p * e) @ weights @ (p * e).T
        np.testing.assert_allclose(beta, p @ y)
        np.testing.assert_allclose(se, np.sqrt(np.diag(expected)))
