"""Description similarity tests for Session 17."""

import unittest

from CO3.Session_17_MinHash_LSH_SimHash.similarity import MinHashLSH, hamming_distance, jaccard_similarity, shingles


class SimilarityTests(unittest.TestCase):
    def test_near_duplicate_is_candidate_and_passes_exact_jaccard(self) -> None:
        original = "Over-ear Bluetooth headphones with adaptive noise cancellation and 30-hour battery life."
        near_copy = "Over-ear Bluetooth headphones with adaptive noise cancellation and 30-hour battery performance."
        index = MinHashLSH(num_permutations=96, bands=24)
        index.add("P1001", original)
        index.add("P2001", near_copy)
        self.assertIn(("P1001", "P2001"), index.candidate_pairs())
        self.assertEqual(index.exact_similar_pairs(0.5), [("P1001", "P2001")])
        match = index.similar_pairs(0.5)[0]
        self.assertGreaterEqual(match["exact_jaccard"], 0.5)
        self.assertLessEqual(abs(match["minhash_estimate"] - match["exact_jaccard"]), 0.15)

    def test_exact_and_hash_distance_helpers(self) -> None:
        self.assertEqual(jaccard_similarity(shingles("red blue green"), shingles("red blue green")), 1)
        self.assertEqual(hamming_distance(0b1010, 0b1001), 2)

    def test_signature_configuration_and_document_ids_are_checked(self) -> None:
        with self.assertRaises(ValueError):
            MinHashLSH(num_permutations=10, bands=3)
        index = MinHashLSH(num_permutations=8, bands=2)
        index.add("same", "a product description")
        with self.assertRaises(ValueError):
            index.add("same", "another description")


if __name__ == "__main__":
    unittest.main()
