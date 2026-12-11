"""Count-Min Sketch for approximate event and query frequencies."""

from __future__ import annotations

import hashlib
import math

from src.measurements import deep_size_bytes


class CountMinSketch:
    """Frequency estimates never fall below observed counts; collisions add error."""

    def __init__(self, width: int = 256, depth: int = 5) -> None:
        if width <= 0 or depth <= 0:
            raise ValueError("width and depth must be greater than zero")
        self.width = width
        self.depth = depth
        self.tables = [[0] * width for _ in range(depth)]
        self.total_count = 0

    def _index(self, row: int, item: str) -> int:
        seed = row.to_bytes(4, "big")
        digest = hashlib.blake2b(seed + str(item).encode("utf-8"), digest_size=8, person=b"sm-market-cms").digest()
        return int.from_bytes(digest, "big") % self.width

    def add(self, item: str, count: int = 1) -> None:
        if count < 0:
            raise ValueError("count must be non-negative")
        if count == 0:
            return
        for row in range(self.depth):
            self.tables[row][self._index(row, item)] += count
        self.total_count += count

    def estimate(self, item: str) -> int:
        return min(self.tables[row][self._index(row, item)] for row in range(self.depth))

    @property
    def epsilon(self) -> float:
        return math.e / self.width

    @property
    def failure_probability_bound(self) -> float:
        return math.exp(-self.depth)

    @property
    def additive_error_bound(self) -> float:
        return self.epsilon * self.total_count

    @property
    def memory_estimate_bytes(self) -> int:
        return deep_size_bytes(self)
