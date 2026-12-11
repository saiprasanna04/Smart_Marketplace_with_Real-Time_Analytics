"""Count-Min Sketch frequency tests for Session 15."""

import unittest
from collections import Counter

from CO3.Session_15_Count_Min_Sketch.count_min_sketch import CountMinSketch


class CountMinSketchTests(unittest.TestCase):
    def test_query_frequency_estimates_bound_exact_counts(self) -> None:
        stream = ["wireless headphones"] * 80 + [f"query-{index % 37}" for index in range(920)]
        exact = Counter(stream)
        sketch = CountMinSketch(width=256, depth=6)
        for query in stream:
            sketch.add(query)
        for query, count in exact.items():
            self.assertGreaterEqual(sketch.estimate(query), count)
            self.assertLessEqual(sketch.estimate(query) - count, sketch.additive_error_bound)
        self.assertLess(sketch.memory_estimate_bytes, 200_000)

    def test_weighted_updates_and_invalid_counts(self) -> None:
        sketch = CountMinSketch(width=32, depth=3)
        sketch.add("P1001", 7)
        self.assertEqual(sketch.estimate("P1001"), 7)
        with self.assertRaises(ValueError):
            sketch.add("P1001", -1)
        with self.assertRaises(ValueError):
            CountMinSketch(width=0)


if __name__ == "__main__":
    unittest.main()
