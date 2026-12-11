"""Misra-Gries and Space-Saving summaries for frequent keys."""

from __future__ import annotations

from src.measurements import deep_size_bytes


class MisraGries:
    """At most k counters; every key above N/(k+1) remains a candidate."""

    def __init__(self, k: int = 5) -> None:
        if k <= 0:
            raise ValueError("k must be greater than zero")
        self.k = k
        self.counters: dict[str, int] = {}
        self.total_count = 0

    def add(self, item: str) -> None:
        key = str(item)
        self.total_count += 1
        if key in self.counters:
            self.counters[key] += 1
        elif len(self.counters) < self.k:
            self.counters[key] = 1
        else:
            for candidate in list(self.counters):
                self.counters[candidate] -= 1
                if self.counters[candidate] == 0:
                    del self.counters[candidate]

    def candidates(self) -> dict[str, int]:
        return dict(self.counters)

    @property
    def memory_estimate_bytes(self) -> int:
        return deep_size_bytes(self)


class SpaceSaving:
    """Bounded summary with top-k candidates and per-counter overestimate errors."""

    def __init__(self, k: int = 5) -> None:
        if k <= 0:
            raise ValueError("k must be greater than zero")
        self.k = k
        self.counters: dict[str, tuple[int, int]] = {}
        self.total_count = 0

    def add(self, item: str) -> None:
        key = str(item)
        self.total_count += 1
        if key in self.counters:
            estimate, error = self.counters[key]
            self.counters[key] = (estimate + 1, error)
        elif len(self.counters) < self.k:
            self.counters[key] = (1, 0)
        else:
            victim = min(self.counters, key=lambda candidate: (self.counters[candidate][0], candidate))
            minimum = self.counters[victim][0]
            del self.counters[victim]
            self.counters[key] = (minimum + 1, minimum)

    def top(self, count: int | None = None) -> list[dict[str, int | str]]:
        rows = [
            {"item": item, "estimate": estimate, "error": error}
            for item, (estimate, error) in self.counters.items()
        ]
        rows.sort(key=lambda row: (-int(row["estimate"]), str(row["item"])))
        return rows if count is None else rows[:count]

    @property
    def memory_estimate_bytes(self) -> int:
        return deep_size_bytes(self)
