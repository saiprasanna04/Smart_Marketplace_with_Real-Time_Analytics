"""Misra-Gries and Space-Saving heavy hitter tests for Session 18."""

import unittest
from collections import Counter

from CO3.Session_18_Heavy_Hitters.heavy_hitters import MisraGries, SpaceSaving


class HeavyHitterTests(unittest.TestCase):
    def test_misra_gries_retains_every_key_above_its_guaranteed_threshold(self) -> None:
        stream = ["wireless"] * 260 + ["laptop"] * 230 + ["headphones"] * 180
        stream += [f"rare-{index}" for index in range(330)]
        exact = Counter(stream)
        k = 5
        summary = MisraGries(k)
        for item in stream:
            summary.add(item)
        required = {item for item, count in exact.items() if count > len(stream) / (k + 1)}
        self.assertTrue(required.issubset(summary.candidates()))
        self.assertLessEqual(len(summary.candidates()), k)

    def test_space_saving_overcounts_only_within_its_error_budget(self) -> None:
        stream = ["wireless"] * 500 + ["laptop"] * 220 + ["headphones"] * 130
        stream += [f"rare-{index % 40}" for index in range(450)]
        exact = Counter(stream)
        k = 8
        summary = SpaceSaving(k)
        for item in stream:
            summary.add(item)
        for row in summary.top():
            actual = exact[row["item"]]
            self.assertGreaterEqual(row["estimate"], actual)
            self.assertLessEqual(row["estimate"] - actual, (len(stream) + k - 1) // k)

    def test_invalid_counter_budget_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            MisraGries(0)
        with self.assertRaises(ValueError):
            SpaceSaving(0)


if __name__ == "__main__":
    unittest.main()
