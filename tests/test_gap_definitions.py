"""Check gap direction, distance, and eligibility in each time window."""
import unittest

import numpy as np
import pandas as pd

import universe


class GapDefinitions(unittest.TestCase):
    def test_direction_distance_and_crossing(self):
        # Percentage points. A change of side need not change the distance.
        for low, high, signed, magnitude in [
            (-3, -1, 2, -2),
            (-1, -3, -2, 2),
            (-2, 2, 4, 0),
            (3, -2, -5, -1),
            (0, 2, 2, 2),
            (2, 2, 0, 0),
        ]:
            with self.subTest(low=low, high=high):
                self.assertEqual(universe.gap_changes(low, high), (signed, magnitude))

    def test_selection_uses_early_returns_and_late_risks(self):
        # Each threshold admits one more row. The fourth is never eligible.
        early = pd.DataFrame({"gap_cagr": [-0.0025, 0.005, -0.01, 0.011]})
        late = pd.DataFrame({
            "gap_cagr": [0.1, 0.1, 0.1, 0.0],
            "gap_low": [-0.03, -0.01, -0.02, 0.01],
            "gap_high": [-0.01, -0.03, 0.02, 0.03],
            "widen": [0.02, -0.02, 0.04, 0.02],
            "magnitude_change": [-0.02, 0.02, 0.0, 0.02],
        })
        lines = universe.summary(early, late).splitlines()
        counts = [list(map(int, row.split("|")[2:6])) for row in lines]
        # Eligible, high gap positive, signed change positive, magnitude change positive.
        self.assertEqual(counts, [[1, 0, 1, 0], [2, 0, 1, 1], [3, 1, 2, 1]])

    def test_exported_gap_measures_in_all_windows(self):
        rows = pd.read_csv(universe.ROOT / "output/universe.csv")
        prefixes = ("", "early_", "late_")
        self.assertEqual(list(rows.columns[-3:]), [p + "magnitude_change" for p in prefixes])
        for p in prefixes:
            with self.subTest(window=p):
                low, high = rows[p + "gap_low"], rows[p + "gap_high"]
                np.testing.assert_allclose(rows[p + "widen"], high - low, atol=1e-14)
                np.testing.assert_allclose(rows[p + "magnitude_change"],
                                           high.abs() - low.abs(), atol=1e-14)
