"""HyperLogLog distinct visitor tests for Session 14."""

import unittest

from CO3.Session_14_HyperLogLog.hyperloglog import HyperLogLog


class HyperLogLogTests(unittest.TestCase):
    def test_repeated_event_ids_do_not_inflate_visitor_estimate(self) -> None:
        events = [f"anon-{index % 80}" for index in range(1200)]
        sketch = HyperLogLog(precision=10)
        for visitor in events:
            sketch.add(visitor)
        self.assertLessEqual(abs(sketch.estimate() - 80) / 80, 0.15)
        self.assertLessEqual(sketch.memory_estimate_bytes, 1800)

    def test_empty_and_small_cardinality_estimates(self) -> None:
        sketch = HyperLogLog(precision=8)
        self.assertEqual(sketch.estimate(), 0)
        for visitor in ("anon-a", "anon-b", "anon-a"):
            sketch.add(visitor)
        self.assertAlmostEqual(sketch.estimate(), 2, delta=0.5)

    def test_precision_is_validated(self) -> None:
        with self.assertRaises(ValueError):
            HyperLogLog(precision=3)


if __name__ == "__main__":
    unittest.main()
