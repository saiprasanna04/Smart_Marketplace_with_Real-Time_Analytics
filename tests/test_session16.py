"""t-digest approximate percentile tests for Session 16."""

import random
import unittest

from CO3.Session_16_T_Digest.t_digest import TDigest
from src.measurements import deep_size_bytes


class TDigestTests(unittest.TestCase):
    def test_percentiles_track_exact_sorted_response_times(self) -> None:
        rng = random.Random(1601)
        values = [rng.lognormvariate(1.2, 0.7) for _ in range(20_000)]
        digest = TDigest(compression=100)
        for value in values:
            digest.add(value)
        ordered = sorted(values)
        for q in (0.5, 0.95, 0.99):
            rank = q * (len(ordered) - 1)
            low, high = int(rank), min(len(ordered) - 1, int(rank) + 1)
            exact = ordered[low] + (ordered[high] - ordered[low]) * (rank - low)
            self.assertLessEqual(abs(digest.quantile(q) - exact) / exact, 0.12)
        self.assertLess(digest.memory_estimate_bytes, deep_size_bytes(values))
        self.assertLess(digest.centroid_count, len(values))

    def test_empty_digest_and_invalid_quantiles_are_rejected(self) -> None:
        digest = TDigest()
        with self.assertRaises(ValueError):
            digest.quantile(0.5)
        digest.add(1.0)
        with self.assertRaises(ValueError):
            digest.quantile(1.1)


if __name__ == "__main__":
    unittest.main()
