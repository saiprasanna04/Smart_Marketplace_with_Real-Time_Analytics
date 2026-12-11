"""HyperLogLog cardinality estimation for anonymous visitor IDs."""

from __future__ import annotations

import hashlib
import math

from src.measurements import deep_size_bytes


class HyperLogLog:
    """Fixed-memory cardinality sketch with small-range linear-counting correction."""

    def __init__(self, precision: int = 10) -> None:
        if not 4 <= precision <= 16:
            raise ValueError("precision must be between 4 and 16")
        self.precision = precision
        self.register_count = 1 << precision
        self.registers = bytearray(self.register_count)

    def add(self, item: str) -> None:
        value = int.from_bytes(
            hashlib.blake2b(str(item).encode("utf-8"), digest_size=8, person=b"sm-market-hll").digest(),
            "big",
        )
        index = value >> (64 - self.precision)
        remainder = value & ((1 << (64 - self.precision)) - 1)
        rank = (64 - self.precision + 1) if remainder == 0 else (64 - self.precision - remainder.bit_length() + 1)
        self.registers[index] = max(self.registers[index], rank)

    def estimate(self) -> float:
        m = self.register_count
        if m == 16:
            alpha = 0.673
        elif m == 32:
            alpha = 0.697
        elif m == 64:
            alpha = 0.709
        else:
            alpha = 0.7213 / (1 + 1.079 / m)
        inverse_sum = sum(2.0 ** -register for register in self.registers)
        raw = alpha * m * m / inverse_sum
        zeros = self.registers.count(0)
        if raw <= 2.5 * m and zeros:
            return m * math.log(m / zeros)
        return raw

    @property
    def relative_standard_error(self) -> float:
        return 1.04 / math.sqrt(self.register_count)

    @property
    def memory_estimate_bytes(self) -> int:
        return deep_size_bytes(self)
