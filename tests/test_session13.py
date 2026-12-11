"""Bloom filter catalogue tests for Session 13."""

import unittest

from CO3.Session_13_Bloom_Filters.bloom_filter import BloomFilter
from src.measurements import deep_size_bytes


class BloomFilterTests(unittest.TestCase):
    def test_inserted_catalogue_ids_are_never_false_negatives(self) -> None:
        ids = [f"P{index:05d}" for index in range(750)]
        bloom = BloomFilter(len(ids), 0.01)
        for product_id in ids:
            bloom.add(product_id)
        self.assertTrue(all(bloom.might_contain(product_id) for product_id in ids))
        self.assertEqual(bloom.storage_bytes, (bloom.bit_count + 7) // 8)
        self.assertLess(bloom.memory_estimate_bytes, deep_size_bytes(set(ids)))

    def test_false_positive_estimate_and_observed_rate_are_reported(self) -> None:
        bloom = BloomFilter(300, 0.01)
        for index in range(300):
            bloom.add(f"P{index}")
        exact = {f"P{index}" for index in range(300)}
        absent = [f"M{index}" for index in range(3000)]
        positives = sum(bloom.might_contain(key) and key not in exact for key in absent)
        self.assertGreaterEqual(bloom.theoretical_false_positive_rate, 0)
        self.assertLessEqual(bloom.theoretical_false_positive_rate, 0.02)
        self.assertLess(positives / len(absent), 0.04)

    def test_invalid_configuration_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            BloomFilter(0)
        with self.assertRaises(ValueError):
            BloomFilter(10, 1.0)


if __name__ == "__main__":
    unittest.main()
