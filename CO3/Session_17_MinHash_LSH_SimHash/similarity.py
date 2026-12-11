"""MinHash, locality-sensitive hashing, and SimHash for product descriptions."""

from __future__ import annotations

import hashlib
import itertools
import re
from collections import defaultdict


_WORD = re.compile(r"[a-z0-9]+")


def shingles(text: str, size: int = 3) -> frozenset[str]:
    """Return normalized word n-grams, retaining short non-empty descriptions."""
    tokens = _WORD.findall(text.casefold())
    if not tokens:
        return frozenset()
    if len(tokens) < size:
        return frozenset({" ".join(tokens)})
    return frozenset(" ".join(tokens[index:index + size]) for index in range(len(tokens) - size + 1))


def jaccard_similarity(left: frozenset[str] | set[str], right: frozenset[str] | set[str]) -> float:
    union = left | right
    return len(left & right) / len(union) if union else 1.0


def simhash(text: str, bits: int = 64) -> int:
    """Compute a word-shingle SimHash fingerprint."""
    if bits <= 0:
        raise ValueError("bits must be greater than zero")
    features = shingles(text)
    if not features:
        return 0
    weights = [0] * bits
    for feature in features:
        digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8, person=b"sm-market-sim").digest()
        value = int.from_bytes(digest, "big")
        for bit in range(bits):
            weights[bit] += 1 if value & (1 << bit) else -1
    return sum(1 << bit for bit, weight in enumerate(weights) if weight >= 0)


def hamming_distance(left: int, right: int) -> int:
    return (left ^ right).bit_count()


class MinHashLSH:
    """Build MinHash signatures and banded LSH buckets for description candidates."""

    def __init__(self, num_permutations: int = 96, bands: int = 24) -> None:
        if num_permutations <= 0 or bands <= 0 or num_permutations % bands:
            raise ValueError("num_permutations must be positive and divisible by bands")
        self.num_permutations = num_permutations
        self.bands = bands
        self.rows_per_band = num_permutations // bands
        self.documents: dict[str, frozenset[str]] = {}
        self.signatures: dict[str, tuple[int, ...]] = {}
        self.fingerprints: dict[str, int] = {}
        self._buckets: dict[tuple[int, tuple[int, ...]], set[str]] = defaultdict(set)

    def _signature(self, features: frozenset[str]) -> tuple[int, ...]:
        if not features:
            return tuple([0] * self.num_permutations)
        result = []
        for seed in range(self.num_permutations):
            prefix = seed.to_bytes(4, "big")
            result.append(min(
                int.from_bytes(hashlib.blake2b(prefix + feature.encode("utf-8"), digest_size=8, person=b"sm-market-min").digest(), "big")
                for feature in features
            ))
        return tuple(result)

    def add(self, document_id: str, text: str) -> None:
        key = str(document_id)
        if key in self.documents:
            raise ValueError(f"duplicate document ID {key!r}")
        features = shingles(text)
        signature = self._signature(features)
        fingerprint = simhash(text)
        self.documents[key] = features
        self.signatures[key] = signature
        self.fingerprints[key] = fingerprint
        if features:
            for band in range(self.bands):
                start = band * self.rows_per_band
                bucket_key = (band, signature[start:start + self.rows_per_band])
                self._buckets[bucket_key].add(key)

    def candidate_pairs(self) -> set[tuple[str, str]]:
        pairs: set[tuple[str, str]] = set()
        for members in self._buckets.values():
            pairs.update(tuple(sorted(pair)) for pair in itertools.combinations(members, 2))
        return pairs

    def simhash_pairs(self, max_distance: int = 10) -> set[tuple[str, str]]:
        if max_distance < 0:
            raise ValueError("max_distance must be non-negative")
        # Eight 8-bit buckets give a cheap candidate set; exact Hamming distance
        # decides which candidates pass the requested threshold.
        buckets: dict[tuple[int, int], set[str]] = defaultdict(set)
        for document_id, fingerprint in self.fingerprints.items():
            if not self.documents[document_id]:
                continue
            for band in range(8):
                buckets[(band, (fingerprint >> (band * 8)) & 0xFF)].add(document_id)
        candidates: set[tuple[str, str]] = set()
        for members in buckets.values():
            candidates.update(tuple(sorted(pair)) for pair in itertools.combinations(members, 2))
        return {
            (left, right) for left, right in candidates
            if hamming_distance(self.fingerprints[left], self.fingerprints[right]) <= max_distance
        }

    def compare(self, left: str, right: str) -> dict[str, float | int]:
        exact = jaccard_similarity(self.documents[left], self.documents[right])
        signature_similarity = sum(
            first == second for first, second in zip(self.signatures[left], self.signatures[right])
        ) / self.num_permutations
        return {
            "exact_jaccard": exact,
            "minhash_estimate": signature_similarity,
            "simhash_hamming_distance": hamming_distance(self.fingerprints[left], self.fingerprints[right]),
        }

    def similar_pairs(self, threshold: float = 0.5, max_simhash_distance: int = 10) -> list[dict[str, str | float | int]]:
        if not 0 <= threshold <= 1:
            raise ValueError("threshold must be between zero and one")
        candidates = self.candidate_pairs() | self.simhash_pairs(max_simhash_distance)
        result = []
        for left, right in sorted(candidates):
            comparison = self.compare(left, right)
            if comparison["exact_jaccard"] >= threshold:
                result.append({"left_id": left, "right_id": right, **comparison})
        return result

    def exact_similar_pairs(self, threshold: float = 0.5) -> list[tuple[str, str]]:
        """Brute-force oracle used to measure candidate recall on small catalogues."""
        return [
            (left, right)
            for left, right in itertools.combinations(sorted(self.documents), 2)
            if jaccard_similarity(self.documents[left], self.documents[right]) >= threshold
        ]

    @property
    def memory_estimate_bytes(self) -> int:
        from src.measurements import deep_size_bytes

        return deep_size_bytes(self)
