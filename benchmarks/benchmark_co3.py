"""Reproducible Phase 3 timing, memory, and oracle comparisons."""

from __future__ import annotations

import csv
import random
import statistics
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from CO3.Session_13_Bloom_Filters.bloom_filter import BloomFilter
from CO3.Session_14_HyperLogLog.hyperloglog import HyperLogLog
from CO3.Session_15_Count_Min_Sketch.count_min_sketch import CountMinSketch
from CO3.Session_16_T_Digest.t_digest import TDigest
from CO3.Session_17_MinHash_LSH_SimHash.similarity import MinHashLSH
from CO3.Session_18_Heavy_Hitters.heavy_hitters import MisraGries, SpaceSaving
from src.catalogue import load_catalogue
from src.measurements import deep_size_bytes


OUTPUT = ROOT / "CO3" / "benchmark_results.csv"
FIELDS = [
    "session", "algorithm", "baseline", "input_size", "median_time_ms",
    "baseline_median_ms", "operations", "memory_estimate_bytes",
    "baseline_memory_bytes", "accuracy_error", "correctness",
]


def median_ms(operation: Callable[[], object], trials: int = 3) -> float:
    samples = []
    for _ in range(trials):
        started = time.perf_counter_ns()
        operation()
        samples.append((time.perf_counter_ns() - started) / 1_000_000)
    return statistics.median(samples)


def add_row(rows: list[dict[str, object]], session: int, algorithm: str, baseline: str,
            size: int, algorithm_time: float, baseline_time: float, operations: int,
            memory: int, baseline_memory: int, error: float, correct: bool) -> None:
    rows.append({
        "session": session,
        "algorithm": algorithm,
        "baseline": baseline,
        "input_size": size,
        "median_time_ms": round(algorithm_time, 6),
        "baseline_median_ms": round(baseline_time, 6),
        "operations": operations,
        "memory_estimate_bytes": memory,
        "baseline_memory_bytes": baseline_memory,
        "accuracy_error": round(error, 8),
        "correctness": str(bool(correct)).lower(),
    })


def benchmark_bloom(rows: list[dict[str, object]], size: int) -> None:
    keys = [f"P{index:08d}" for index in range(size)]
    misses = [f"M{index:08d}" for index in range(256)]

    def run_bloom() -> BloomFilter:
        sketch = BloomFilter(size, 0.01)
        for key in keys:
            sketch.add(key)
        for key in keys:
            sketch.might_contain(key)
        for key in misses:
            sketch.might_contain(key)
        return sketch

    def run_set() -> set[str]:
        exact = set(keys)
        for key in keys:
            key in exact
        for key in misses:
            key in exact
        return exact

    sketch = run_bloom()
    exact = set(keys)
    false_positives = sum(sketch.might_contain(key) and key not in exact for key in misses)
    add_row(rows, 13, "BloomFilter", "Python set membership", size,
            median_ms(run_bloom), median_ms(run_set), size * 2 + len(misses),
            sketch.memory_estimate_bytes, deep_size_bytes(exact), false_positives / len(misses),
            all(sketch.might_contain(key) for key in keys) and false_positives / len(misses) <= 0.08)


def benchmark_hll(rows: list[dict[str, object]], size: int) -> None:
    visitors = [f"anon-{index % max(1, size // 2):08d}" for index in range(size)]

    def run_hll() -> HyperLogLog:
        sketch = HyperLogLog(precision=10)
        for visitor in visitors:
            sketch.add(visitor)
        sketch.estimate()
        return sketch

    def run_set() -> set[str]:
        return set(visitors)

    sketch = run_hll()
    exact = set(visitors)
    estimate_error = abs(sketch.estimate() - len(exact)) / max(1, len(exact))
    add_row(rows, 14, "HyperLogLog", "exact visitor set", size,
            median_ms(run_hll), median_ms(run_set), size,
            sketch.memory_estimate_bytes, deep_size_bytes(exact), estimate_error,
            estimate_error <= 0.15)


def benchmark_cms(rows: list[dict[str, object]], size: int) -> None:
    stream = [f"query-{index % 500}" for index in range(size)]
    exact = Counter(stream)

    def run_sketch() -> CountMinSketch:
        sketch = CountMinSketch(width=512, depth=5)
        for item in stream:
            sketch.add(item)
        for item in exact:
            sketch.estimate(item)
        return sketch

    def run_counter() -> Counter[str]:
        counter: Counter[str] = Counter()
        for item in stream:
            counter[item] += 1
        return counter

    sketch = run_sketch()
    max_error = max(sketch.estimate(item) - count for item, count in exact.items())
    add_row(rows, 15, "CountMinSketch", "exact Counter", size,
            median_ms(run_sketch), median_ms(run_counter), size + len(exact),
            sketch.memory_estimate_bytes, deep_size_bytes(exact), max_error,
            max_error >= 0 and max_error <= sketch.additive_error_bound)


def benchmark_tdigest(rows: list[dict[str, object]], size: int) -> None:
    rng = random.Random(1600 + size)
    values = [rng.lognormvariate(1.4, 0.8) for _ in range(size)]
    quantiles = (0.50, 0.95, 0.99)

    def run_digest() -> TDigest:
        digest = TDigest(compression=100)
        for value in values:
            digest.add(value)
        for q in quantiles:
            digest.quantile(q)
        return digest

    def run_sorted() -> list[float]:
        return sorted(values)

    digest = run_digest()
    ordered = sorted(values)
    errors = []
    for q in quantiles:
        rank = q * (size - 1)
        low, high = int(rank), min(size - 1, int(rank) + 1)
        exact = ordered[low] + (ordered[high] - ordered[low]) * (rank - low)
        errors.append(abs(digest.quantile(q) - exact) / max(exact, 1e-12))
    max_error = max(errors)
    add_row(rows, 16, "TDigest", "exact sorted quantiles", size,
            median_ms(run_digest), median_ms(run_sorted), size + len(quantiles),
            digest.memory_estimate_bytes, deep_size_bytes(values), max_error,
            max_error <= 0.15)


def benchmark_similarity(rows: list[dict[str, object]], size: int) -> None:
    base_descriptions = [str(row["description"]) for row in load_catalogue()]
    suffixes = ("", " refreshed edition", " updated model", " revised design")
    documents = {
        f"P{index:06d}": base_descriptions[index % len(base_descriptions)] + suffixes[index % len(suffixes)]
        for index in range(size)
    }
    threshold = 0.5

    def run_lsh() -> MinHashLSH:
        index = MinHashLSH(num_permutations=64, bands=16)
        for document_id, description in documents.items():
            index.add(document_id, description)
        index.similar_pairs(threshold, max_simhash_distance=12)
        return index

    def run_brute_force() -> int:
        # The exact pairwise path in the same implementation is the oracle.
        index = MinHashLSH(num_permutations=16, bands=4)
        for document_id, description in documents.items():
            index.add(document_id, description)
        return len(index.exact_similar_pairs(threshold))

    index = run_lsh()
    exact_pairs = set(index.exact_similar_pairs(threshold))
    candidates = index.candidate_pairs() | index.simhash_pairs(12)
    missed = sum(pair not in candidates for pair in exact_pairs)
    recall_error = missed / max(1, len(exact_pairs))
    add_row(rows, 17, "MinHash-LSH-SimHash", "exact all-pairs Jaccard", size,
            median_ms(run_lsh), median_ms(run_brute_force), size * (size - 1) // 2,
            index.memory_estimate_bytes, deep_size_bytes(documents), recall_error,
            missed == 0)


def benchmark_heavy_hitters(rows: list[dict[str, object]], size: int) -> None:
    rng = random.Random(1800 + size)
    stream = [f"hot-{index % 4}" if index % 2 == 0 else f"tail-{rng.randrange(100)}" for index in range(size)]
    exact = Counter(stream)
    k = 10

    def run_summaries() -> tuple[MisraGries, SpaceSaving]:
        mg, ss = MisraGries(k), SpaceSaving(k)
        for item in stream:
            mg.add(item)
            ss.add(item)
        mg.candidates()
        ss.top()
        return mg, ss

    def run_counter() -> Counter[str]:
        counter: Counter[str] = Counter()
        for item in stream:
            counter[item] += 1
        return counter

    mg, ss = run_summaries()
    required = {item for item, count in exact.items() if count > size / (k + 1)}
    candidates = mg.candidates()
    ss_rows = ss.top()
    ss_bounds = all(
        int(row["estimate"]) >= exact[str(row["item"])]
        and int(row["estimate"]) - exact[str(row["item"])] <= (size + k - 1) // k
        for row in ss_rows
    )
    correct = required.issubset(candidates) and ss_bounds
    memory = mg.memory_estimate_bytes + ss.memory_estimate_bytes
    add_row(rows, 18, "Misra-Gries + Space-Saving", "exact Counter", size,
            median_ms(run_summaries), median_ms(run_counter), size * 2,
            memory, deep_size_bytes(exact), float(len(required - set(candidates))), correct)


def main() -> None:
    rows: list[dict[str, object]] = []
    for size in (1_000, 10_000, 100_000):
        benchmark_bloom(rows, size)
        benchmark_hll(rows, size)
        benchmark_cms(rows, size)
        benchmark_tdigest(rows, size)
        benchmark_heavy_hitters(rows, size)
    for size in (32, 128, 256):
        benchmark_similarity(rows, size)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    passed = sum(row["correctness"] == "true" for row in rows)
    print(f"Wrote {len(rows)} benchmark rows to {OUTPUT.relative_to(ROOT)}; {passed}/{len(rows)} oracle checks passed.")
    for row in rows:
        print(
            f"S{row['session']} {row['algorithm']} N={row['input_size']}: "
            f"{row['median_time_ms']} ms, {row['memory_estimate_bytes']} B, "
            f"error={row['accuracy_error']}, oracle={row['correctness']}"
        )


if __name__ == "__main__":
    main()
