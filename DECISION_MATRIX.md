# Decision matrix

| Component | Choice | Evidence / justification |
|---|---|---|
| A: plain-language extraction | Hybrid (rule + optional LLM confirmation) | 50/50 expected ready/clarify outcomes; LLM benefit unproven, confirmation required |
| A: input eligibility, rounding, slabs, rebates, surcharge | Rule | Exact local fixture comparisons and repeat runs in RESULTS_A.md; auditable ledger |
| A: change management | Hybrid (LLM candidate + human review + rule gate) | Stale-law failures detected by fixture gate; no query-time AI required |
| B: schema | rule | Held-out 100.00% recall, 0.00% clean alert proxy; calibration picked family |
| B: type | rule | Held-out 100.00% recall, 0.00% clean alert proxy; calibration picked family |
| B: date_format | rule | Held-out 100.00% recall, 0.00% clean alert proxy; calibration picked family |
| B: swapped_geo | rule | Held-out 100.00% recall, 0.00% clean alert proxy; calibration picked family |
| B: exact_duplicate | rule | Held-out 100.00% recall, 0.00% clean alert proxy; calibration picked family |
| B: near_duplicate | rule | Held-out 99.15% recall, 0.09% clean alert proxy; calibration picked family |
| B: agency_null_spike | statistical | Held-out 100.00% recall, 0.00% clean alert proxy; calibration picked family |
| B: time_order | rule | Held-out 100.00% recall, 0.00% clean alert proxy; calibration picked family |
| B: zip_borough | rule | Held-out 100.00% recall, 0.00% clean alert proxy; calibration picked family |
| B: complaint_descriptor | rule | Held-out 100.00% recall, 1.53% clean alert proxy; calibration picked family |
| B: resolution_status | rule | Held-out 100.00% recall, 0.85% clean alert proxy; calibration picked family |
| B: pii | rule | Held-out 100.00% recall, 0.00% clean alert proxy; calibration picked family |
| B: ambiguous semantic candidates | Hybrid advisory (disabled default) | No verified live benefit yet; only add model review after matched-batch evidence and PII policy |
| B: quarantine and routing | Rule | Explicit severity; preserve raw lineage, prevent invalid data reaching dashboard |
| B: scale/profile | Statistical | Per-customer baseline and empirical drift; no LLM per row |
