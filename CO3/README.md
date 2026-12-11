# CO3 — Probabilistic Data Structures (Sessions 13–18)

This phase implements six working algorithms and connects their outputs to the existing Smart Marketplace catalogue, event data, admin analytics, and session workspace. The uploaded project-detailing DOCX covers only CO1 Sessions 1–6; it does not specify Phase 3. These implementations follow the six requirements in the supplied Phase 3 request.

All event records in `data/events.csv` are deterministic demo data. They do not represent real visitors. Product search events do not include the IDs of returned products, so product popularity uses view and purchase events.

## Session implementations

| Session | Implementation | Marketplace use and comparison |
|---|---|---|
| 13 — Bloom filters | `Session_13_Bloom_Filters/bloom_filter.py` uses a byte-array bit vector and double hashing. | A filter cached by catalogue version rejects definitely absent product IDs before the exact product lookup. The analytics compares inserted catalogue IDs with an exact set and probes absent IDs to measure false positives. A positive is only “maybe present”; exact lookup remains authoritative. Deletes require rebuilding the filter. |
| 14 — HyperLogLog | `Session_14_HyperLogLog/hyperloglog.py` uses hashed registers and small-range linear counting. | Estimates unique anonymous visitor IDs from the event stream; compares the estimate with the exact set and reports the standard error and fixed register memory. It cannot remove individual visitors. |
| 15 — Count-Min Sketch | `Session_15_Count_Min_Sketch/count_min_sketch.py` keeps a seeded width-by-depth counter table. | Estimates normalized query frequencies and product view/purchase frequencies. The admin output shows top rows beside exact fixture counts, the additive error bound, and the failure probability. Hash collisions can overcount. |
| 16 — t-digest | `Session_16_T_Digest/t_digest.py` compresses latency observations into weighted centroids with smaller clusters in the tails. | Estimates p50, p95, and p99 search-call latency and compares them with exact sorted-sample quantiles. The admin view uses captured search-call timings when available; otherwise it times local replays of recorded search queries. Latencies are machine- and load-dependent. |
| 17 — MinHash, LSH, and SimHash | `Session_17_MinHash_LSH_SimHash/similarity.py` builds word-trigram MinHash signatures, banded LSH buckets, and SimHash fingerprints. | Finds description candidates, verifies them with exact shingle Jaccard, and reports candidate recall against all-pairs comparison. The current 32-product catalogue has no pair at the configured 0.35 threshold; a near-copy derived from a catalogue description validates detection. Similarity is lexical, not semantic, and LSH can miss pairs. |
| 18 — Heavy hitters | `Session_18_Heavy_Hitters/heavy_hitters.py` implements Misra-Gries and Space-Saving. | Summarizes frequent search queries and product view/purchase events. It checks Misra-Gries’ `N/(k+1)` candidate guarantee and Space-Saving’s overcount bound against exact counters. Misra-Gries outputs candidates, not exact frequencies. |

Each session module is imported directly by `src/phase3_services.py`. `tests/test_session13.py` through `tests/test_session18.py` cover correctness, error behavior, approximation, and exact comparisons. `tests/test_phase2_integration.py` also checks the connected Phase 3 data and API.

## Integration

- `/api/analytics/probabilistic` returns all six current Phase 3 results and acceptance checks.
- `/api/admin/data` includes the same Phase 3 payload. `/admin` renders it in six compact cards using the existing admin styling.
- Product detail lookup checks the catalogue-version Bloom filter first, then performs an exact lookup whenever the filter says “maybe”. Catalogue edits change the version and rebuild the cached filter.
- The existing `/workspace` roadmap and session pages include Sessions 13–18, live algorithm output, acceptance checks, and benchmark rows when present.
- The customer Smart Cart storefront, routes, visual design, cart, wishlist, search, and checkout remain in place.

## Run the application

From the repository root in PowerShell:

```powershell
python dashboard.py
```

Open `http://127.0.0.1:8501` for the Smart Cart storefront, `/admin` for catalogue and analytics, and `/workspace` for the project session workspace. The project has no added third-party runtime dependency.

## Run tests and benchmarks

Run the Phase 3 tests:

```powershell
python -B -m pytest --import-mode=importlib tests/test_session13.py tests/test_session14.py tests/test_session15.py tests/test_session16.py tests/test_session17.py tests/test_session18.py tests/test_phase2_integration.py -q -p no:cacheprovider
```

Reproduce all Phase 3 timing and memory comparisons at 1,000, 10,000, and 100,000 events (and 32, 128, and 256 descriptions for Session 17):

```powershell
python -B benchmarks/benchmark_co3.py
```

The script writes `CO3/benchmark_results.csv`. It reports local median timings, exact-baseline timings, recursive Python object-size estimates, approximation error, and oracle status. Memory figures are not process RSS. Timings are specific to the machine and Python build.

## Recorded benchmark results

Generated by `python -B benchmarks/benchmark_co3.py` in this environment. Each row compares the complete sketch operation with the named exact baseline; `error` units vary by algorithm as described below. All 18 rows passed their oracle checks.

| Session / algorithm | N | Sketch median ms | Exact median ms | Sketch bytes | Exact bytes | Error | Oracle |
|---|---:|---:|---:|---:|---:|---:|:---:|
| Bloom filter | 1,000 IDs | 12.4128 | 0.0913 | 2,026 | 82,984 | 1.5625% observed FPR | Pass |
| Bloom filter | 10,000 IDs | 105.4841 | 1.0554 | 12,777 | 1,024,504 | 1.1719% observed FPR | Pass |
| Bloom filter | 100,000 IDs | 1,623.8745 | 26.8798 | 120,577 | 9,194,520 | 0.3906% observed FPR | Pass |
| HyperLogLog | 1,000 events | 1.7907 | 0.0410 | 1,612 | 59,984 | 6.4250% relative error | Pass |
| HyperLogLog | 10,000 events | 19.8582 | 0.7276 | 1,580 | 794,504 | 3.6094% relative error | Pass |
| HyperLogLog | 100,000 events | 249.6152 | 11.9528 | 1,548 | 4,797,368 | 5.0691% relative error | Pass |
| Count-Min Sketch | 1,000 events | 11.4312 | 0.2061 | 21,643 | 37,990 | 2 max overcount | Pass |
| Count-Min Sketch | 10,000 events | 86.9102 | 1.5489 | 21,611 | 37,990 | 20 max overcount | Pass |
| Count-Min Sketch | 100,000 events | 1,381.9720 | 22.3632 | 40,171 | 37,990 | 200 max overcount | Pass |
| t-digest | 1,000 samples | 1.4059 | 0.1069 | 26,480 | 32,856 | 0.0838% max relative quantile error | Pass |
| t-digest | 10,000 samples | 11.9607 | 1.4766 | 43,688 | 325,176 | 0.0905% max relative quantile error | Pass |
| t-digest | 100,000 samples | 193.3352 | 40.6443 | 63,108 | 3,200,984 | 0.0430% max relative quantile error | Pass |
| MinHash/LSH/SimHash | 32 descriptions | 58.9491 | 27.7952 | 344,702 | 6,691 | 0 missed-pair fraction | Pass |
| MinHash/LSH/SimHash | 128 descriptions | 270.9935 | 106.0224 | 766,752 | 23,794 | 0 missed-pair fraction | Pass |
| MinHash/LSH/SimHash | 256 descriptions | 548.8709 | 233.8415 | 1,591,408 | 46,518 | 0 missed-pair fraction | Pass |
| Misra-Gries + Space-Saving | 1,000 events | 1.7404 | 0.1555 | 3,445 | 8,466 | 0 missed guaranteed candidates | Pass |
| Misra-Gries + Space-Saving | 10,000 events | 17.5755 | 1.5204 | 3,822 | 9,178 | 0 missed guaranteed candidates | Pass |
| Misra-Gries + Space-Saving | 100,000 events | 287.9367 | 22.4079 | 3,756 | 11,082 | 0 missed guaranteed candidates | Pass |

The sketches save memory at scale for membership, cardinality, quantiles, and heavy hitters. The pure-Python sketches take longer than their exact baselines in these runs, and MinHash signatures use more memory than the small exact description set. These measurements show memory/accuracy trade-offs, not a claim that the Python versions are faster. Small streams can also cost more memory than exact structures before a digest compresses enough centroids.

## Sample catalogue/event results

The admin analytics currently reports:

- Bloom filter: 32 catalogue IDs, 39 bits-array bytes, zero false negatives, and 4 positives among 512 absent-ID probes (0.7813% empirical versus 0.9996% theoretical FPR).
- HyperLogLog: 8.128 estimated unique IDs versus 8 exact visitors across the 120 demo events (1.5958% relative error, 256 registers).
- Count-Min Sketch: exact agreement for the displayed top query and product-event counts in this fixture. The product stream contains 90 views/purchases; the search stream contains 30 queries.
- t-digest: 30 measured local replay samples; p50, p95, and p99 matched the exact sorted quantiles on this small sample. With only 30 centroids, it has not reduced memory yet.
- Similarity: no catalogue pair exceeded 0.35 exact Jaccard among 496 brute-force pairs. The near-copy fixture scored 0.8333 exact and MinHash Jaccard and was returned by LSH.
- Heavy hitters: five frequent queries each occurred 6 times. The product activity stream’s Space-Saving estimates satisfy the configured error bound; exact counts are shown only for this small demo fixture.

## Verification record

The implementation run completed with:

- Python: 168 passed, using `python -B -m pytest --import-mode=importlib -q -p no:cacheprovider`. Importlib mode is needed because CO1/CO2 and the root `tests/` contain duplicate test basenames.
- Node cart tests: 5 passed.
- JavaScript syntax checks: dashboard, admin, storefront, and cart scripts passed `node --check`.
- Playwright Chromium: 10 storefront/admin acceptance checks passed, including all 32 local product images, search, cart/wishlist, checkout, and admin create/edit/delete. No browser console errors or failed requests.
- Phase 3 browser check: Sessions 13 and 17 rendered in the existing workspace; all six admin Phase 3 cards rendered as verified; no page errors.
- Phase 3 benchmarks: 18 of 18 sizes/algorithm comparisons passed their configured exact-oracle checks.
