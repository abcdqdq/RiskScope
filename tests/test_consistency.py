import json
import unittest
import sqlite3
from pathlib import Path


class CrossCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stats=json.loads(Path('output/summary.json').read_text(encoding='utf8'))
        cls.inf=json.loads(Path('output/inference.json').read_text(encoding='utf8'))['main']

    def test_sql_replicates_python(self):
        with sqlite3.connect('data/risk.db') as con:
            rows=con.execute(Path('sql/risk_check.sql').read_text()).fetchall()
        self.assertEqual(len(rows),6)
        for reg,portfolio,n,var,es in rows:
            metric=self.stats[reg][portfolio]
            self.assertEqual(metric['n'],n)
            self.assertAlmostEqual(metric['vol']**2,var,places=12)
            self.assertAlmostEqual(metric['es'],es,places=12)

    def test_two_way_decomposition(self):
        for k in 'ab':
            x=self.stats['shift'][k]
            self.assertAlmostEqual(x['scale']+x['dependence'],self.stats['high'][k]['vol']-self.stats['low'][k]['vol'])
        gap=self.stats['shift']['b']['total']-self.stats['shift']['a']['total']
        self.assertAlmostEqual(gap,self.inf['vol']['estimate'])

    def test_paired_tail_gap(self):
        def delta(regime):
            return self.stats[regime]['b']['es'] - self.stats[regime]['a']['es']
        self.assertAlmostEqual(delta('high')-delta('low'),self.inf['es']['estimate'])
