"""Independent checks on ingestion, strategy arithmetic and the exported match set."""
from contextlib import closing
from io import BytesIO
from itertools import combinations
import sqlite3
import unittest
from zipfile import ZipFile

import numpy as np
import pandas as pd

import etl
import research


class DataTests(unittest.TestCase):
    def test_french_percentage_and_missing_codes(self):
        def parse(value):
            buf = BytesIO()
            buf.name = "sample.zip"
            with ZipFile(buf, "w") as archive:
                archive.writestr("r.csv", f"Weighted\n,A,B\n20200110,1.2,{value}\n\n"
                                          "Other\n,A,B\n20200110,2.4,5\n")
            return list(etl.french_rows(buf, ["A", "B"], "Weighted"))

        self.assertEqual(parse(-0.3), [("2020-01-10", 0.012, -0.003)])
        for code in (-99.99, -999):
            with self.subTest(code=code), self.assertRaises(ValueError):
                parse(code)

    def test_sql_lags_rebuilt_from_raw_macro_observations(self):
        with closing(sqlite3.connect("file:data/risk.db?mode=ro", uri=True)) as db:
            calendar = pd.read_sql("SELECT date FROM stock_factors ORDER BY date", db).date
            macro = pd.read_sql("SELECT * FROM macro", db).pivot(
                index="date", columns="series", values="value")
            panel = pd.read_sql("SELECT * FROM panel ORDER BY date", db, index_col="date")
        self.assertTrue(panel.index.is_unique)
        for series, shift in (("vix", 1), ("dgs10", 2)):
            # Include the warm-up month and non-equity trading dates in as-of matching.
            raw = macro[series].dropna().sort_index()
            close = raw.reindex(calendar, method="ffill")
            np.testing.assert_array_equal(panel[series], close.loc[panel.index])
            np.testing.assert_array_equal(panel[series + "_lag"], close.shift(shift).loc[panel.index])


class PortfolioTests(unittest.TestCase):
    def test_equal_weight_portfolios_and_zero_cost_rebalancing(self):
        frame = research.panel()
        for key, names in (("a", etl.INDUSTRIES), ("b", ["BusEq", "Money", "Enrgy"])):
            with self.subTest(portfolio=key):
                x = frame[names]
                expected = x.sum(axis=1) / len(names)
                np.testing.assert_allclose(frame[key], expected, atol=1e-14)
                np.testing.assert_allclose(research.simulate(x), expected, atol=1e-14)

    def test_compound_return_drawdown_and_first_recovery(self):
        # Wealth from an initial 1.00 is 1.25, 1.00, 0.75, 1.50, 1.35.
        x = pd.Series([0.25, -0.2, -0.25, 1, -0.1], index=pd.date_range("2022-01-01", periods=5))
        s = research.path_stats(x, 0*x, years=2)
        self.assertAlmostEqual(s["total"], 0.35)
        self.assertAlmostEqual(s["cagr"], np.sqrt(1.35) - 1)
        self.assertAlmostEqual(s["mdd"], -0.4)
        self.assertEqual((s["peak"], s["trough"], s["recovered"]),
                         ("2022-01-01", "2022-01-03", "2022-01-04"))

    def test_initial_loss_can_remain_unrecovered(self):
        x = pd.Series([-0.2, 0.1], index=pd.date_range("2022-01-01", periods=2))
        s = research.path_stats(x, 0*x, years=1)
        self.assertAlmostEqual(s["mdd"], -0.2)
        self.assertEqual(s["peak"], "期初")
        self.assertIsNone(s["recovered"])

    def test_euler_contributions_match_individual_portfolio_betas(self):
        x = pd.DataFrame({"a": [1, 2, 3, -1], "b": [4, 0, 2, -2], "c": [-1, 1, 0, 2]})
        p = x.mean(axis=1)
        result = research.attribution(x, x.columns)
        expected = np.array([x[k].cov(p) / p.var() / 3 for k in x])
        np.testing.assert_allclose([result["contributions"][k] for k in x], expected)
        self.assertAlmostEqual(sum(result["contributions"].values()), 1)
        self.assertAlmostEqual(result["effective"], 1 / np.square(expected).sum())

    def test_month_end_drift_and_cost_on_both_trade_sides(self):
        x = pd.DataFrame([[1, 0], [1, 0], [0, 1]],
                         index=pd.to_datetime(["2022-01-28", "2022-01-31", "2022-02-01"]))
        # Weights drift to 2/3 and 1/3. A rebalance sells 1/6 and buys 1/6.
        # At month-end they instead reach 4/5 and 1/5, for total turnover 3/5.
        # No terminal liquidation is assumed.
        daily = research.simulate(x, monthly=False, cost=0.003)
        monthly = research.simulate(x, monthly=True, cost=0.003)
        np.testing.assert_allclose(daily, [1.5 * 0.999 - 1, 1.5 * 0.999 - 1, 0.5])
        np.testing.assert_allclose(monthly, [0.5, (5/3) * (1 - 0.003 * 3/5) - 1, 0.5])

    def test_regimes_use_lagged_vix_and_partition_boundaries(self):
        f = research.panel().iloc[:18].copy()
        f["vix_lag"] = np.repeat([14.99, 15.0, 24.99, 25.0], [3, 4, 5, 6])
        f["vix"] = 40.0
        stats = research.calculate(f)
        for state, size in (("low", 3), ("mid", 9), ("high", 6)):
            self.assertEqual(stats[state]["a"]["n"], size)
            self.assertNotIn("mdd", stats[state]["b"])

    def test_exported_universe_and_return_match_in_each_window(self):
        f = research.panel()
        rows = pd.read_csv("output/universe.csv").set_index("names", verify_integrity=True)
        triples = list(combinations(etl.INDUSTRIES, 3))
        names = ["|".join(t) for t in triples]
        self.assertCountEqual(rows.index, names)
        rows = rows.loc[names]
        for prefix, sample in (("", f), ("early_", f.loc[:"2012"]), ("late_", f.loc["2013":])):
            with self.subTest(window=prefix):
                years = sample.index.year.nunique()
                benchmark = (1 + sample.a).prod() ** (1 / years) - 1
                r = {k: sample[k].to_numpy() for k in etl.INDUSTRIES}
                gaps = np.array([np.prod(1 + (r[i]+r[j]+r[k])/3) ** (1 / years) - 1 - benchmark
                                 for i, j, k in triples])
                np.testing.assert_allclose(rows[prefix + "gap_cagr"], gaps, atol=1e-12)
                np.testing.assert_array_equal(rows[prefix + "matched"], np.abs(gaps) <= 0.005)


if __name__ == "__main__":
    unittest.main()
