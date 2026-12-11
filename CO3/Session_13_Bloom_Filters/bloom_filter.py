"""A compact Bloom filter for catalogue membership prechecks."""

from __future__ import annotations

import hashlib
import math

from src.measurements import deep_size_bytes


class BloomFilter:
    """Probabilistic set with no false negatives and configurable false positives."""

    def __init__(self, capacity: int, false_positive_rate: float = 0.01) -> None:
        if capacity <= 0:
            raise ValueError("capacity must be greater than zero")
        if not 0 < false_positive_rate < 1:
            raise ValueError("false_positive_rate must be between zero and one")
        self.capacity = capacity
        self.target_false_positive_rate = false_positive_rate
        self.bit_count = max(1, math.ceil(-capacity * math.log(false_positive_rate) / math.log(2) ** 2))
        self.hash_count = max(1, round(self.bit_count / capacity * math.log(2)))
        self._bits = bytearray((self.bit_count + 7) // 8)
        self.insertions = 0

    def _positions(self, item: str) -> range | tuple[int, ...]:
        raw = hashlib.blake2b(str(item).encode("utf-8"), digest_size=16, person=b"sm-market-bloom").digest()
        first = int.from_bytes(raw[:8], "big")
        second = int.from_bytes(raw[8:], "big") | 1
        return tuple((first + index * second) % self.bit_count for index in range(self.hash_count))

    def add(self, item: str) -> None:
        for position in self._positions(item):
            self._bits[position >> 3] |= 1 << (position & 7)
        self.insertions += 1

    def might_contain(self, item: str) -> bool:
        return all(self._bits[position >> 3] & (1 << (position & 7)) for position in self._positions(item))

    @property
    def theoretical_false_positive_rate(self) -> float:
        return (1 - math.exp(-self.hash_count * self.insertions / self.bit_count)) ** self.hash_count

    @property
    def storage_bytes(self) -> int:
        return (self.bit_count + 7) // 8

    @property
    def memory_estimate_bytes(self) -> int:
        return deep_size_bytes(self)
