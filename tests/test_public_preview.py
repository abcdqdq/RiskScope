"""Regression checks for the public/private data boundary and chart sampling."""
import unittest
import math

from preview import aggregate
from research import panel


class PreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df = panel()
        cls.preview = aggregate(cls.df)

    def test_chart_dates_are_month_ends_only(self):
        self.assertEqual(set(self.preview), {'ranges', 'rates'})
        for view in self.preview['ranges']:
            period = self.df.loc[view['start']:view['dates'][-1]]
            monthly = period.groupby(period.index.to_period('M')).tail(1)
            self.assertEqual(view['dates'], monthly.index.strftime('%Y-%m-%d').tolist())
            for series in view['series']:
                seq = {k for k, v in series.items() if isinstance(v, list)}
                self.assertEqual(seq, {'nav', 'dd', 'rolling'})
                for key in seq:
                    self.assertEqual(len(series[key]), len(monthly))

    def test_drawdown_card_uses_daily_closes(self):
        for view in self.preview['ranges']:
            period = self.df.loc[view['start']:view['dates'][-1]]
            for key, series in zip(['a','b','mkt'], view['series']):
                growth = (1 + period[key]).cumprod()
                dd = growth / growth.cummax().clip(lower=1) - 1
                self.assertAlmostEqual(series['md'], dd.min())
                self.assertLessEqual(series['md'], min(series['dd'])+1e-6)

    def test_tail_observations_are_ranked_separately(self):
        for view in self.preview['ranges']:
            period = self.df.loc[view['start']:view['dates'][-1]]
            stress = period[period.vix_lag >= 25]
            n = math.ceil(len(stress) / 20)
            ranks = stress[['a','b']].rank(method='first')
            self.assertEqual(view['tail'], dict(count=n, common=int((ranks <= n).all(axis=1).sum())))
