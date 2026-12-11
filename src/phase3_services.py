"""Live Phase 3 algorithm demonstrations connected to catalogue and event data."""

from __future__ import annotations

import math
import time
from collections import Counter
from collections.abc import Iterable, Sequence
from typing import Any

from CO3.Session_13_Bloom_Filters.bloom_filter import BloomFilter
from CO3.Session_14_HyperLogLog.hyperloglog import HyperLogLog
from CO3.Session_15_Count_Min_Sketch.count_min_sketch import CountMinSketch
from CO3.Session_16_T_Digest.t_digest import TDigest
from CO3.Session_17_MinHash_LSH_SimHash.similarity import MinHashLSH
from CO3.Session_18_Heavy_Hitters.heavy_hitters import MisraGries, SpaceSaving
from src.catalogue import load_catalogue
from src.measurements import deep_size_bytes
from src.marketplace import search_marketplace_products
from src.phase2_services import EVENTS_PATH, load_event_rows


def _exact_quantile(values: Sequence[float], q: float) -> float:
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = q * (len(ordered) - 1)
    lower = math.floor(rank)
    upper = math.ceil(rank)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (rank - lower)


def _search_latency_replay(
    products: list[dict[str, Any]], event_rows: list[dict[str, str]]
) -> list[float]:
    """Measure real marketplace search calls using the recorded demo queries."""
    samples = []
    for event in event_rows:
        if event["event_type"] != "search":
            continue
        started = time.perf_counter_ns()
        search_marketplace_products(products, query=event["query"])
        samples.append((time.perf_counter_ns() - started) / 1_000_000)
    return samples


def build_phase3_payload(
    products: list[dict[str, Any]] | None = None,
    event_rows: list[dict[str, str]] | None = None,
    latency_samples_ms: Iterable[float] | None = None,
) -> dict[str, Any]:
    """Run all six algorithms and compare estimates with exact local oracles."""
    products = products if products is not None else load_catalogue()
    event_rows = event_rows if event_rows is not None else load_event_rows(EVENTS_PATH)
    product_ids = [str(row["product_id"]) for row in products]
    product_by_id = {str(row["product_id"]): row for row in products}
    exact_ids = set(product_ids)

    bloom = BloomFilter(max(1, len(product_ids)), 0.01)
    for product_id in product_ids:
        bloom.add(product_id)
    probes = [f"ABSENT-PHASE3-{index:04d}" for index in range(512)]
    bloom_positive_absent = sum(bloom.might_contain(key) for key in probes)
    bloom_false_negatives = sum(not bloom.might_contain(key) for key in product_ids)
    session13 = {
        "catalogue_size": len(product_ids),
        "bit_count": bloom.bit_count,
        "hash_count": bloom.hash_count,
        "bit_storage_bytes": bloom.storage_bytes,
        "memory_estimate_bytes": bloom.memory_estimate_bytes,
        "exact_set_memory_bytes": deep_size_bytes(exact_ids),
        "target_false_positive_rate": bloom.target_false_positive_rate,
        "theoretical_false_positive_rate": bloom.theoretical_false_positive_rate,
        "false_positive_probes": len(probes),
        "false_positives": bloom_positive_absent,
        "empirical_false_positive_rate": bloom_positive_absent / max(1, len(probes)),
        "false_negatives": bloom_false_negatives,
        "acceptance_passed": bloom_false_negatives == 0 and all(bloom.might_contain(item) for item in product_ids),
        "limitations": "A positive result means maybe present; confirm with the exact catalogue. Inserts are supported, deletes require rebuilding.",
    }

    visitor_ids = [row["anonymous_user_id"] for row in event_rows]
    exact_visitors = len(set(visitor_ids))
    hll = HyperLogLog(precision=8)
    for visitor_id in visitor_ids:
        hll.add(visitor_id)
    visitor_estimate = hll.estimate()
    visitor_error = abs(visitor_estimate - exact_visitors) / max(1, exact_visitors)
    session14 = {
        "event_count": len(visitor_ids),
        "exact_unique_visitors": exact_visitors,
        "estimated_unique_visitors": round(visitor_estimate, 3),
        "absolute_error": round(abs(visitor_estimate - exact_visitors), 3),
        "relative_error": round(visitor_error, 6),
        "relative_standard_error": round(hll.relative_standard_error, 6),
        "register_count": hll.register_count,
        "memory_estimate_bytes": hll.memory_estimate_bytes,
        "exact_set_memory_bytes": deep_size_bytes(set(visitor_ids)),
        "acceptance_passed": visitor_error <= 0.25,
        "limitations": "Estimate is approximate and has no per-event deletion; relative standard error is about 1.04/sqrt(registers).",
    }

    query_stream = [row["query"].strip().casefold() for row in event_rows if row["event_type"] == "search"]
    product_stream = [
        row["product_id"] for row in event_rows
        if row["event_type"] in {"view", "purchase"} and row["product_id"]
    ]
    exact_queries = Counter(query_stream)
    exact_products = Counter(product_stream)
    query_sketch = CountMinSketch(width=128, depth=5)
    product_sketch = CountMinSketch(width=128, depth=5)
    for query in query_stream:
        query_sketch.add(query)
    for product_id in product_stream:
        product_sketch.add(product_id)
    query_rows = [
        {"query": query, "exact_count": count, "estimated_count": query_sketch.estimate(query)}
        for query, count in exact_queries.most_common(5)
    ]
    product_rows = [
        {
            "product_id": product_id,
            "title": str(product_by_id.get(product_id, {}).get("title", product_id)),
            "exact_count": count,
            "estimated_count": product_sketch.estimate(product_id),
        }
        for product_id, count in exact_products.most_common(5)
    ]
    max_query_error = max((row["estimated_count"] - row["exact_count"] for row in query_rows), default=0)
    max_product_error = max((row["estimated_count"] - row["exact_count"] for row in product_rows), default=0)
    session15 = {
        "query_stream_count": len(query_stream),
        "product_event_count": len(product_stream),
        "top_queries": query_rows,
        "top_product_events": product_rows,
        "query_sketch": {
            "width": query_sketch.width,
            "depth": query_sketch.depth,
            "additive_error_bound": query_sketch.additive_error_bound,
            "failure_probability_bound": query_sketch.failure_probability_bound,
            "memory_estimate_bytes": query_sketch.memory_estimate_bytes,
            "exact_counter_memory_bytes": deep_size_bytes(exact_queries),
        },
        "product_sketch": {
            "width": product_sketch.width,
            "depth": product_sketch.depth,
            "additive_error_bound": product_sketch.additive_error_bound,
            "failure_probability_bound": product_sketch.failure_probability_bound,
            "memory_estimate_bytes": product_sketch.memory_estimate_bytes,
            "exact_counter_memory_bytes": deep_size_bytes(exact_products),
        },
        "maximum_top_item_overcount": max(max_query_error, max_product_error),
        "acceptance_passed": (
            all(row["estimated_count"] >= row["exact_count"] for row in query_rows + product_rows)
            and max_query_error <= query_sketch.additive_error_bound
            and max_product_error <= product_sketch.additive_error_bound
        ),
        "limitations": "Counts never understate observed frequencies; hash collisions only add counts. Product frequency uses view/purchase events because search rows do not record result product IDs.",
    }

    supplied_latencies = list(latency_samples_ms) if latency_samples_ms is not None else []
    if supplied_latencies:
        latency_values = [float(value) for value in supplied_latencies]
        latency_source = "measured live marketplace search requests"
    else:
        latency_values = _search_latency_replay(products, event_rows)
        latency_source = "measured local replay of recorded search-event queries"
    if not latency_values:
        latency_values = [1.0, 1.3, 1.7, 2.1, 2.9, 4.0, 6.5]
        latency_source = "deterministic sample; no search events were available"
    if any(value < 0 or not math.isfinite(value) for value in latency_values):
        raise ValueError("latency samples must be finite and non-negative")
    digest = TDigest(compression=80)
    for value in latency_values:
        digest.add(value)
    percentile_rows = []
    for label, quantile in (("p50", 0.50), ("p95", 0.95), ("p99", 0.99)):
        estimate = digest.quantile(quantile)
        exact = _exact_quantile(latency_values, quantile)
        percentile_rows.append({
            "percentile": label,
            "quantile": quantile,
            "estimate_ms": round(estimate, 6),
            "exact_ms": round(exact, 6),
            "absolute_error_ms": round(abs(estimate - exact), 6),
        })
    session16 = {
        "sample_count": len(latency_values),
        "source": latency_source,
        "percentiles": percentile_rows,
        "centroid_count": digest.centroid_count,
        "compression": digest.compression,
        "memory_estimate_bytes": digest.memory_estimate_bytes,
        "exact_sample_memory_bytes": deep_size_bytes(latency_values),
        "acceptance_passed": all(row["absolute_error_ms"] <= max(1.0, row["exact_ms"] * 0.15) for row in percentile_rows),
        "limitations": "Quantiles are estimates from weighted centroids; latency measurements vary by machine and concurrent load.",
    }

    descriptions = {str(row["product_id"]): str(row.get("description", "")) for row in products}
    similarity = MinHashLSH(num_permutations=96, bands=24)
    for product_id, description in descriptions.items():
        similarity.add(product_id, description)
    duplicate_threshold = 0.35
    candidate_pairs = similarity.candidate_pairs() | similarity.simhash_pairs(max_distance=12)
    exact_pairs = similarity.exact_similar_pairs(duplicate_threshold)
    matched_pairs = similarity.similar_pairs(duplicate_threshold, max_simhash_distance=12)
    candidate_recall = (
        sum(pair in candidate_pairs for pair in exact_pairs) / len(exact_pairs)
        if exact_pairs else None
    )
    fixture_source = descriptions.get(product_ids[0], "wireless headphones with adaptive noise cancellation and long battery life") if product_ids else "wireless headphones with adaptive noise cancellation and long battery life"
    fixture_copy = fixture_source.replace("life", "performance")
    if fixture_copy == fixture_source:
        fixture_copy = fixture_source + " with a similar battery-life design"
    fixture_index = MinHashLSH(num_permutations=96, bands=24)
    fixture_index.add("catalogue-example", fixture_source)
    fixture_index.add("near-copy-example", fixture_copy)
    fixture_comparison = fixture_index.compare("catalogue-example", "near-copy-example")
    fixture_detected = (
        ("catalogue-example", "near-copy-example") in fixture_index.candidate_pairs()
        and fixture_comparison["exact_jaccard"] >= duplicate_threshold
    )
    session17 = {
        "catalogue_size": len(descriptions),
        "shingle_size_words": 3,
        "minhash_permutations": similarity.num_permutations,
        "lsh_bands": similarity.bands,
        "lsh_rows_per_band": similarity.rows_per_band,
        "jaccard_threshold": duplicate_threshold,
        "lsh_candidate_pairs": len(similarity.candidate_pairs()),
        "combined_candidate_pairs": len(candidate_pairs),
        "brute_force_pairs_checked": len(descriptions) * (len(descriptions) - 1) // 2,
        "exact_similar_pairs": exact_pairs,
        "detected_catalogue_pairs": matched_pairs,
        "candidate_recall_against_oracle": candidate_recall,
        "near_copy_fixture": {
            "exact_jaccard": fixture_comparison["exact_jaccard"],
            "minhash_estimate": fixture_comparison["minhash_estimate"],
            "simhash_hamming_distance": fixture_comparison["simhash_hamming_distance"],
            "detected": fixture_detected,
        },
        "memory_estimate_bytes": similarity.memory_estimate_bytes,
        "acceptance_passed": (
            fixture_detected
            and all(float(row["exact_jaccard"]) >= duplicate_threshold for row in matched_pairs)
        ),
        "limitations": "LSH can miss similar pairs and SimHash/MinHash are approximate; exact Jaccard verification rejects weak candidates. Similarity is lexical, not semantic.",
    }

    top_k = 5
    query_mg = MisraGries(top_k)
    query_ss = SpaceSaving(top_k)
    product_mg = MisraGries(top_k)
    product_ss = SpaceSaving(top_k)
    for query in query_stream:
        query_mg.add(query)
        query_ss.add(query)
    for product_id in product_stream:
        product_mg.add(product_id)
        product_ss.add(product_id)
    mg_query_candidates = query_mg.candidates()
    mg_product_candidates = product_mg.candidates()
    query_guaranteed = {
        query for query, count in exact_queries.items() if count > len(query_stream) / (top_k + 1)
    }
    product_guaranteed = {
        item for item, count in exact_products.items() if count > len(product_stream) / (top_k + 1)
    }
    ss_query_rows = query_ss.top()
    ss_product_rows = product_ss.top()
    ss_bounds_hold = all(
        int(row["estimate"]) >= exact_queries[str(row["item"])]
        and int(row["estimate"]) - exact_queries[str(row["item"])] <= math.ceil(len(query_stream) / top_k)
        for row in ss_query_rows
    ) and all(
        int(row["estimate"]) >= exact_products[str(row["item"])]
        and int(row["estimate"]) - exact_products[str(row["item"])] <= math.ceil(len(product_stream) / top_k)
        for row in ss_product_rows
    )
    session18 = {
        "k": top_k,
        "queries": {
            "stream_size": len(query_stream),
            "exact_top": [{"item": key, "count": count} for key, count in exact_queries.most_common(top_k)],
            "misra_gries_candidates": [
                {"item": key, "residual_count": count, "exact_count": exact_queries[key]}
                for key, count in sorted(mg_query_candidates.items(), key=lambda pair: (-pair[1], pair[0]))
            ],
            "space_saving_top": [
                {**row, "exact_count": exact_queries[str(row["item"])]} for row in ss_query_rows
            ],
            "misra_gries_memory_bytes": query_mg.memory_estimate_bytes,
            "space_saving_memory_bytes": query_ss.memory_estimate_bytes,
        },
        "products": {
            "stream_size": len(product_stream),
            "frequency_source": "view and purchase events; search events have no result product ID",
            "exact_top": [{"item": key, "count": count} for key, count in exact_products.most_common(top_k)],
            "misra_gries_candidates": [
                {"item": key, "residual_count": count, "exact_count": exact_products[key]}
                for key, count in sorted(mg_product_candidates.items(), key=lambda pair: (-pair[1], pair[0]))
            ],
            "space_saving_top": [
                {
                    **row,
                    "title": str(product_by_id.get(str(row["item"]), {}).get("title", row["item"])),
                    "exact_count": exact_products[str(row["item"])],
                }
                for row in ss_product_rows
            ],
            "misra_gries_memory_bytes": product_mg.memory_estimate_bytes,
            "space_saving_memory_bytes": product_ss.memory_estimate_bytes,
        },
        "misra_gries_guaranteed_query_candidates_present": query_guaranteed.issubset(mg_query_candidates),
        "misra_gries_guaranteed_product_candidates_present": product_guaranteed.issubset(mg_product_candidates),
        "space_saving_error_bounds_hold": ss_bounds_hold,
        "acceptance_passed": (
            query_guaranteed.issubset(mg_query_candidates)
            and product_guaranteed.issubset(mg_product_candidates)
            and ss_bounds_hold
        ),
        "limitations": "Misra-Gries returns candidates, not exact frequencies. Space-Saving estimates can overcount within a bounded error; exact counters are shown for this small fixture only.",
    }

    return {
        "event_source": "data/events.csv",
        "catalogue_source": "data/products.csv or current versioned admin catalogue",
        "event_count": len(event_rows),
        "session13": session13,
        "session14": session14,
        "session15": session15,
        "session16": session16,
        "session17": session17,
        "session18": session18,
        "acceptance_passed": all(
            session["acceptance_passed"]
            for session in (session13, session14, session15, session16, session17, session18)
        ),
    }
