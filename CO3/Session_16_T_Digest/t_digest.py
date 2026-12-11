"""A bounded-centroid t-digest sketch for response-time quantiles."""

from __future__ import annotations

from src.measurements import deep_size_bytes


class TDigest:
    """Streaming quantile sketch using a tail-sensitive centroid size scale."""

    def __init__(self, compression: int = 100) -> None:
        if compression < 10:
            raise ValueError("compression must be at least 10")
        self.compression = compression
        self.centroids: list[tuple[float, int]] = []
        self.count = 0
        self.minimum: float | None = None
        self.maximum: float | None = None

    def add(self, value: float) -> None:
        number = float(value)
        if not self.centroids:
            self.minimum = self.maximum = number
        else:
            self.minimum = min(self.minimum, number)  # type: ignore[arg-type]
            self.maximum = max(self.maximum, number)  # type: ignore[arg-type]
        self.centroids.append((number, 1))
        self.count += 1
        if len(self.centroids) > self.compression * 20:
            self._compress()

    def _compress(self) -> None:
        if len(self.centroids) < 2:
            return
        ordered = sorted(self.centroids)
        merged: list[tuple[float, int]] = []
        mean, weight = ordered[0]
        cumulative = 0
        for next_mean, next_weight in ordered[1:]:
            q = (cumulative + (weight + next_weight) / 2) / self.count
            max_weight = max(1.0, 4 * self.count * q * (1 - q) / self.compression)
            if weight + next_weight <= max_weight:
                combined = weight + next_weight
                mean = (mean * weight + next_mean * next_weight) / combined
                weight = combined
            else:
                merged.append((mean, weight))
                cumulative += weight
                mean, weight = next_mean, next_weight
        merged.append((mean, weight))
        self.centroids = merged

    def quantile(self, q: float) -> float:
        if not 0 <= q <= 1:
            raise ValueError("q must be between zero and one")
        if not self.count:
            raise ValueError("quantile is undefined for an empty digest")
        self._compress()
        if q == 0:
            return float(self.minimum)
        if q == 1:
            return float(self.maximum)
        target = q * (self.count - 1)
        centers: list[tuple[float, float]] = []
        cumulative = 0
        for mean, weight in self.centroids:
            centers.append((cumulative + (weight - 1) / 2, mean))
            cumulative += weight
        if target <= centers[0][0]:
            return centers[0][1]
        for (left_rank, left_mean), (right_rank, right_mean) in zip(centers, centers[1:]):
            if target <= right_rank:
                if right_rank == left_rank:
                    return (left_mean + right_mean) / 2
                fraction = (target - left_rank) / (right_rank - left_rank)
                return left_mean + fraction * (right_mean - left_mean)
        return centers[-1][1]

    @property
    def centroid_count(self) -> int:
        self._compress()
        return len(self.centroids)

    @property
    def memory_estimate_bytes(self) -> int:
        self._compress()
        return deep_size_bytes(self)
