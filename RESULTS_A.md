# Project A — Income-tax evaluation

Environment: Python 3.12.7, arm64. Latency is this execution host, not a physical laptop. Final amounts use statutory nearest-₹10 rounding; exact means exact integer equality against independent local fixtures.

| Implementation | FY | Exact / attempted | Accuracy | Arithmetic trace consistent | p50 ms | p95 ms | Same tax ×10 | API USD / 1,000 regime calls |
|---|---|---:|---:|---:|---:|---:|---|---:|
| hand_coded | 2024-25 | 748/748 (planned 748) | 100.00% | 748/748 | 0.034 | 0.048 | True | $0.000000 |
| hand_coded | 2025-26 | 748/748 (planned 748) | 100.00% | 748/748 | 0.027 | 0.037 | True | $0.000000 |
| compiled | 2024-25 | 748/748 (planned 748) | 100.00% | 748/748 | 0.024 | 0.028 | True | $0.000000 |
| compiled | 2025-26 | 748/748 (planned 748) | 100.00% | 748/748 | 0.023 | 0.027 | True | $0.000000 |
| llm_query | 2024-25 | 2/2 (planned 2) | 100.00% | 1/2 | 2108.110 | 2108.110 | False | N/A (pricing unset) |
| llm_query | 2025-26 | 2/2 (planned 2) | 100.00% | 1/2 | 2086.388 | 2086.388 | True | N/A (pricing unset) |

Notes: a full comparison request calls both regimes, so double per-regime API cost. Zero API cost does not mean zero compute cost. Arithmetic consistency is not proof of legal citation correctness. LLM errors count as failed attempts, not fabricated outputs; an incomplete run is not full-suite accuracy.

Parser clarification/ready classification: **50/50** labelled descriptions. Scope-limited pattern parser; Gemini extraction is opt-in and requires explicit confirmation.

Official calculator checks: **0/30** evidence-backed manual entries, 0 match. Local fixtures are not official calculator results. Fill data/official_calculator_checks.csv from the portal before submission.

## Task 5 — FY 2025-26 change log

| Method | Change | Stale new-regime silent failures | Regression replay time | Actual amendment implementation time |
|---|---|---:|---:|---|
| hand_coded | New year branch, slabs and 87A amount/threshold | 280/374 | 0.0173s | Not separately timed during build |
| compiled | Add year-keyed DSL record; interpreter unchanged | 280/374 | 0.0150s | Not separately timed during build |
| Query-time LLM | Replace versioned digest + FY pin; replay fixtures | Not measured without live calls | Not measured | Not measured |

Stale-law control intentionally uses FY24 new regime for FY25 requests, then compares to FY25 fixture values. Changed results are silent without the regression gate. No fictional engineering elapsed times.

## Final design (within two pages)

Ship **deterministic calculation + strict input validation**. Input -> parse labels (rule) -> optional LLM extraction with quoted evidence (human confirms) -> eligibility validation (rule) -> immutable FY-tagged DSL / deterministic engine -> clause-linked ledger -> compare old/new tax. If both regimes tie, report no difference. Do not send salary to a third-party model by default. LLM query-time computation is experiment-only until independently proven superior; it offers no clear advantage for arithmetic.

At 100,000 users, two deterministic regime computations each: 200,000 local evaluations; compute estimate from observed p95 and concurrency, not promised wall time. Zero marginal model calls for structured users; if 10% opt into parsing, 10,000 model calls multiplied by measured token price. Cache only anonymized versioned rule metadata; not raw salaries. Protect inputs, validate schema, log version and redacted calculation trace.

Budget change: freeze current rules + source hash, add the next FY config and official-source diff, stage candidate from Gemini without executing generated code, get human/tax expert review, compare 30+ official examples and boundary regression, shadow production, activate new year version in allowlist; roll back by version. Fail closed on unsupported FY, incomplete data, invalid config and missing attestations. No special-rate or non-salary cases in scope.

## Remaining limitations

- Actual Gemini query-time and Gemini-compiled comparison require an API key, quotas and configured paid-tier prices (free tier is not a scaling assumption). Current compiled DSL was authored by ChatGPT using the rule digest, fixture-tested, not human-reviewed.
- Official manual calculator cross-checks remain an acceptance gate. Review with tax expert before using this as real financial advice.
- Fixed complete-year HRA circumstances; eligible medical and interest claims are explicitly provided. Excluded income and complex claims need rejection or further clarification.
- See artifacts/a_benchmark.json for per-case errors, repeat outcomes and trace consistency.
