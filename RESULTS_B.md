# Project B — NYC 311 data-quality evaluation

Official snapshot: 6,000 rows; source population 3,224,723. First 500 sorted keys in each month, not representative random sample. SHA-256: 5845466b243bcf7dca9dccfafd5dc9f773c459184fe7b8318bbd6f3a84d2b313.
Split by seeded shuffle: 3600 train, 1170 calibration, 1174 test after structural screening. Target corruption rate: 10.00%; schema corruption necessarily affects all rows.

Clean alert rate is an **unadjudicated false-alarm proxy** on screened real records. Screening uses hard rules, so hard-rule FPR is optimistic. Each test injects one issue type at a time; labels are positions replaced/modified by injector. Real unresolved anomalies in noninjected rows are not guaranteed false positives. Calibration selection uses recall − 2×clean alert rate with 0.02 rule preference; never select on test.

## Real raw-data findings (snapshot signals)

| Field | Missing count |
|---|---:|
| unique_key | 0 |
| created_date | 0 |
| closed_date | 100 |
| agency | 0 |
| complaint_type | 0 |
| descriptor | 93 |
| borough | 0 |
| status | 0 |
| resolution_description | 43 |
| incident_zip | 72 |
| latitude | 70 |
| longitude | 70 |
| incident_address | 187 |

| Signal | Rows flagged | Example (redacted) |
|---|---:|---|
| schema | 0 | —: — |
| type | 0 | —: — |
| date_format | 0 | —: — |
| swapped_geo | 0 | —: — |
| exact_duplicate | 0 | —: — |
| near_duplicate | 101 | 078a605d7bdc: similar request within 120s at same location; earlier row 93 |
| agency_null_spike | 0 | —: — |
| time_order | 4 | fca86468b2e7: closed_date precedes created_date |
| zip_borough | 0 | —: — |
| complaint_descriptor | 41 | 9c1ce00762ee: descriptor outside observed complaint vocabulary |
| resolution_status | 45 | 51bcd110f00d: explicit resolution phrase conflicts with status |
| pii | 150 | 80b2c2d6fe7c: contact-pattern match (text suppressed) |

### Full-year server-side aggregate checks

NYC API snapshot query at 2026-12-21T19:41:05.439068+00:00; live dataset can change.

| Aggregate | 2023 count |
|---|---:|
| population | 3224723 |
| missing_closed_date | 61231 |
| missing_descriptor | 39318 |
| missing_latitude | 48579 |
| missing_longitude | 48579 |
| missing_incident_zip | 38520 |
| missing_resolution | 45853 |
| closed_before_created | 4313 |
| swapped_coordinates | 0 |

## Per-corruption held-out comparison

| Problem | Detector | Injected / rows | Detected | Detection rate | Clean alert rate | Dirty noninjected alert rate | Rows/s | API USD / 1M rows | Explanation example |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| schema | rule | 1174/1174 | 1174 | 100.00% | 0.00% | N/A | 37625 | $0 API | Missing ['agency']; unexpected ['renamed_agency'] |
| schema | statistical | 1174/1174 | 1174 | 100.00% | 0.00% | N/A | 38506 | $0 API | column signature differs from modal training signature |
| schema | hybrid | 1174/1174 | 1174 | 100.00% | 0.00% | N/A | 19092 | $0 API | Missing ['agency']; unexpected ['renamed_agency'] |
| schema | LLM | NOT RUN | N/A | N/A | N/A | N/A | N/A | N/A | Gemini key/live quota required |
| type | rule | 117/1174 | 117 | 100.00% | 0.00% | 0.00% | 39216 | $0 API | latitude has unexpected type |
| type | statistical | 117/1174 | 117 | 100.00% | 0.00% | 0.00% | 38757 | $0 API | rare runtime type in latitude |
| type | hybrid | 117/1174 | 117 | 100.00% | 0.00% | 0.00% | 19539 | $0 API | latitude has unexpected type |
| type | LLM | NOT RUN | N/A | N/A | N/A | N/A | N/A | N/A | Gemini key/live quota required |
| date_format | rule | 117/1174 | 117 | 100.00% | 0.00% | 0.00% | 39519 | $0 API | created_date not a valid ISO timestamp |
| date_format | statistical | 117/1174 | 117 | 100.00% | 0.00% | 0.00% | 39200 | $0 API | rare date representation in created_date |
| date_format | hybrid | 117/1174 | 117 | 100.00% | 0.00% | 0.00% | 19737 | $0 API | created_date not a valid ISO timestamp |
| date_format | LLM | NOT RUN | N/A | N/A | N/A | N/A | N/A | N/A | Gemini key/live quota required |
| swapped_geo | rule | 117/1174 | 117 | 100.00% | 0.00% | 0.00% | 32281 | $0 API | latitude looks like NYC longitude and vice versa |
| swapped_geo | statistical | 117/1174 | 117 | 100.00% | 1.53% | 1.61% | 38846 | $0 API | coordinate outside empirical 0.5–99.5 percentile envelope |
| swapped_geo | hybrid | 117/1174 | 117 | 100.00% | 0.00% | 0.00% | 19639 | $0 API | latitude looks like NYC longitude and vice versa |
| swapped_geo | LLM | NOT RUN | N/A | N/A | N/A | N/A | N/A | N/A | Gemini key/live quota required |
| exact_duplicate | rule | 117/1174 | 117 | 100.00% | 0.00% | 0.00% | 39982 | $0 API | identical full row already appeared |
| exact_duplicate | statistical | 117/1174 | 117 | 100.00% | 0.00% | 0.00% | 39245 | $0 API | repeated fingerprint or key |
| exact_duplicate | hybrid | 117/1174 | 117 | 100.00% | 0.00% | 0.00% | 19832 | $0 API | identical full row already appeared |
| exact_duplicate | LLM | NOT RUN | N/A | N/A | N/A | N/A | N/A | N/A | Gemini key/live quota required |
| near_duplicate | rule | 117/1174 | 116 | 99.15% | 0.09% | 0.09% | 26580 | $0 API | similar request within 120s at same location; earlier row 236 |
| near_duplicate | statistical | 117/1174 | 117 | 100.00% | 0.43% | 0.38% | 26407 | $0 API | similarity candidate at row 236 |
| near_duplicate | hybrid | 117/1174 | 116 | 99.15% | 0.09% | 0.09% | 13313 | $0 API | similar request within 120s at same location; earlier row 236 |
| near_duplicate | LLM | NOT RUN | N/A | N/A | N/A | N/A | N/A | N/A | Gemini key/live quota required |
| agency_null_spike | rule | 117/1174 | 0 | 0.00% | 0.00% | 0.00% | 40030 | $0 API | No alert |
| agency_null_spike | statistical | 117/1174 | 117 | 100.00% | 0.00% | 0.00% | 39159 | $0 API | null rate z-score 12.88 |
| agency_null_spike | hybrid | 117/1174 | 117 | 100.00% | 0.00% | 0.00% | 20156 | $0 API | null rate z-score 12.88 |
| agency_null_spike | LLM | NOT RUN | N/A | N/A | N/A | N/A | N/A | N/A | Gemini key/live quota required |
| time_order | rule | 117/1174 | 117 | 100.00% | 0.00% | 0.00% | 39756 | $0 API | closed_date precedes created_date |
| time_order | statistical | 117/1174 | 117 | 100.00% | 0.00% | 0.00% | 38700 | $0 API | duration below empirical lower quantile |
| time_order | hybrid | 117/1174 | 117 | 100.00% | 0.00% | 0.00% | 20021 | $0 API | closed_date precedes created_date |
| time_order | LLM | NOT RUN | N/A | N/A | N/A | N/A | N/A | N/A | Gemini key/live quota required |
| zip_borough | rule | 117/1174 | 117 | 100.00% | 0.00% | 0.00% | 39323 | $0 API | ZIP and borough absent from verified training combinations |
| zip_borough | statistical | 117/1174 | 117 | 100.00% | 0.00% | 0.00% | 38695 | $0 API | low smoothed conditional likelihood |
| zip_borough | hybrid | 117/1174 | 117 | 100.00% | 0.00% | 0.00% | 19984 | $0 API | ZIP and borough absent from verified training combinations |
| zip_borough | LLM | NOT RUN | N/A | N/A | N/A | N/A | N/A | N/A | Gemini key/live quota required |
| complaint_descriptor | rule | 117/1174 | 117 | 100.00% | 1.53% | 1.70% | 38974 | $0 API | descriptor outside observed complaint vocabulary |
| complaint_descriptor | statistical | 117/1174 | 117 | 100.00% | 4.60% | 4.64% | 38773 | $0 API | low smoothed conditional likelihood |
| complaint_descriptor | hybrid | 117/1174 | 117 | 100.00% | 1.53% | 1.70% | 19936 | $0 API | descriptor outside observed complaint vocabulary |
| complaint_descriptor | LLM | NOT RUN | N/A | N/A | N/A | N/A | N/A | N/A | Gemini key/live quota required |
| resolution_status | rule | 117/1174 | 117 | 100.00% | 0.85% | 0.76% | 39648 | $0 API | explicit resolution phrase conflicts with status |
| resolution_status | statistical | 117/1174 | 116 | 99.15% | 0.09% | 0.09% | 39654 | $0 API | unseen short resolution/status combination |
| resolution_status | hybrid | 117/1174 | 117 | 100.00% | 0.85% | 0.76% | 20526 | $0 API | explicit resolution phrase conflicts with status |
| resolution_status | LLM | NOT RUN | N/A | N/A | N/A | N/A | N/A | N/A | Gemini key/live quota required |
| pii | rule | 117/1174 | 117 | 100.00% | 0.00% | 0.00% | 39606 | $0 API | contact-pattern match (text suppressed) |
| pii | statistical | 117/1174 | 40 | 34.19% | 0.43% | 0.47% | 38832 | $0 API | unusual contact-like character/token distribution; not definitive |
| pii | hybrid | 117/1174 | 117 | 100.00% | 0.00% | 0.00% | 19808 | $0 API | contact-pattern match (text suppressed) |
| pii | LLM | NOT RUN | N/A | N/A | N/A | N/A | N/A | N/A | Gemini key/live quota required |

## Hybrid end-to-end

Selected policy: schema: rule, type: rule, date_format: rule, swapped_geo: rule, exact_duplicate: rule, near_duplicate: rule, agency_null_spike: statistical, time_order: rule, zip_borough: rule, complaint_descriptor: rule, resolution_status: rule, pii: rule. Offline hybrid detects **2460/2461** planted row labels across 12 independently corrupted batches; pooled throughput 19,058 rows/s, zero model API spend.

This prototype executes both detector families before taking the calibrated winner per check; a production implementation should execute only necessary component checks. Near-duplicate indexing is per batch; distributed dedup needs a customer-keyed state store. A live advisory LLM path is implemented for semantic disputes and a stable sample, but not included in offline numbers.

## Scale design (within two pages)

50 million rows/day = ~579 rows/s average; measured prototype speed 19,058 rows/s implies ~0.73 CPU worker-hours/day at benchmark speed, not a capacity SLO. At 10× peak, 5,787 rows/s; parallel workers by customer and partition, load-test wide batches and hot customers. Batch/partition within an arriving customer schema; schema contract, nullability and per-customer empirical profile versioning. Quarantine structural defects and emit review-only semantic candidates; never silently drop valid dashboard rows.

Use streaming hashes for exact duplicates across partitions and a TTL keyed by customer/location/time for near duplicates. Profile rare categories, learn per-customer baselines from approved clean historical samples, monitor drift, and alert on groups not individual nulls. Reject unknown schemas until mapped. Alert with check/version, counts, sample redacted evidence, confidence, severity and affected dashboard metric. Keep PII local; redact or block before any model call on real customer data.

At 0.1% sampling, 50,000 rows/day; with 20 rows per LLM request that's 2,500 calls/day. At 1%, 25,000 calls/day. Actual paid cost = calls × measured mean token cost; token prices/quota are configurable, not assumed free. Only enable LLM after matched-size measured benefit on labelled review sets. Cap per-customer daily calls; backpressure/degrade to cheap checks. Track latency, queue lag, human review precision, escalation volume and unit cost.

Limitations: sampled raw profile, injected corruption patterns can be easier than real defects, clean FPR proxy, no exhaustive adjudication of semantic issues/names, short in-host throughput rather than laptop benchmark; external Gemini metrics pending unless a live run above supplies them.
