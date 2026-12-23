"""Render Markdown directly from measured JSON; no hand-written metrics."""
import json,statistics,platform
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def pct(x):return "N/A" if x is None else f"{100*x:.2f}%"
def money(x):return "N/A (pricing unset)" if x is None else f"${x:.6f}"
def generate(a,b):
    aa=["# Project A — Income-tax evaluation","",f"Environment: Python {platform.python_version()}, {platform.machine()}. Latency is this execution host, not a physical laptop. Final amounts use statutory nearest-₹10 rounding; exact means exact integer equality against independent local fixtures.", "",
        "| Implementation | FY | Exact / attempted | Accuracy | Arithmetic trace consistent | p50 ms | p95 ms | Same tax ×10 | API USD / 1,000 regime calls |",
        "|---|---|---:|---:|---:|---:|---:|---|---:|"]
    for method,years in a["results"].items():
        if years is None:
            aa.append(f"| {method} | both | NOT RUN | N/A | N/A | N/A | N/A | N/A | N/A |");continue
        for y,x in years.items():
            aa.append(f"| {method} | {y} | {x['exact']}/{x['attempted']} (planned {x['planned']}) | {pct(x['accuracy'])} | {x['audit_consistent']}/{x['attempted']} | {x['p50_ms']:.3f} | {x['p95_ms']:.3f} | {x['deterministic_10']} | {money(x['api_usd_per_1000_calls'])} |")
    aa+=["","Notes: a full comparison request calls both regimes, so double per-regime API cost. Zero API cost does not mean zero compute cost. Arithmetic consistency is not proof of legal citation correctness. LLM errors count as failed attempts, not fabricated outputs; an incomplete run is not full-suite accuracy.",
         "",f"Parser clarification/ready classification: **{a['parser']['status_correct']}/{a['parser']['cases']}** labelled descriptions. Scope-limited pattern parser; Gemini extraction is opt-in and requires explicit confirmation.",
         "",f"Official calculator checks: **{a['official_calculator']['checked']}/{a['official_calculator']['planned']}** evidence-backed manual entries, {a['official_calculator']['matched']} match. Local fixtures are not official calculator results. Fill data/official_calculator_checks.csv from the portal before submission.",
         "","## Task 5 — FY 2025-26 change log","",
         "| Method | Change | Stale new-regime silent failures | Regression replay time | Actual amendment implementation time |","|---|---|---:|---:|---|"]
    for k,x in a["stale_law_control"].items():
        change="New year branch, slabs and 87A amount/threshold" if k=="hand_coded" else "Add year-keyed DSL record; interpreter unchanged"
        aa.append(f"| {k} | {change} | {x['silent_wrong_if_stale_new_regime']}/{x['cases']} | {x['regression_replay_seconds']:.4f}s | Not separately timed during build |")
    aa+=["| Query-time LLM | Replace versioned digest + FY pin; replay fixtures | Not measured without live calls | Not measured | Not measured |",
         "","Stale-law control intentionally uses FY24 new regime for FY25 requests, then compares to FY25 fixture values. Changed results are silent without the regression gate. No fictional engineering elapsed times.",
         "","## Final design (within two pages)","",
         "Ship **deterministic calculation + strict input validation**. Input -> parse labels (rule) -> optional LLM extraction with quoted evidence (human confirms) -> eligibility validation (rule) -> immutable FY-tagged DSL / deterministic engine -> clause-linked ledger -> compare old/new tax. If both regimes tie, report no difference. Do not send salary to a third-party model by default. LLM query-time computation is experiment-only until independently proven superior; it offers no clear advantage for arithmetic.",
         "",
         "At 100,000 users, two deterministic regime computations each: 200,000 local evaluations; compute estimate from observed p95 and concurrency, not promised wall time. Zero marginal model calls for structured users; if 10% opt into parsing, 10,000 model calls multiplied by measured token price. Cache only anonymized versioned rule metadata; not raw salaries. Protect inputs, validate schema, log version and redacted calculation trace.",
         "",
         "Budget change: freeze current rules + source hash, add the next FY config and official-source diff, stage candidate from Gemini without executing generated code, get human/tax expert review, compare 30+ official examples and boundary regression, shadow production, activate new year version in allowlist; roll back by version. Fail closed on unsupported FY, incomplete data, invalid config and missing attestations. No special-rate or non-salary cases in scope.",
         "","## Remaining limitations","",
         "- Actual Gemini query-time and Gemini-compiled comparison require an API key, quotas and configured paid-tier prices (free tier is not a scaling assumption). Current compiled DSL was authored by ChatGPT using the rule digest, fixture-tested, not human-reviewed.",
         "- Official manual calculator cross-checks remain an acceptance gate. Review with tax expert before using this as real financial advice.",
         "- Fixed complete-year HRA circumstances; eligible medical and interest claims are explicitly provided. Excluded income and complex claims need rejection or further clarification.",
         "- See artifacts/a_benchmark.json for per-case errors, repeat outcomes and trace consistency."]
    (ROOT/"RESULTS_A.md").write_text("\n".join(aa)+"\n")
    bb=["# Project B — NYC 311 data-quality evaluation","",f"Official snapshot: {b['manifest']['sample_rows']:,} rows; source population {b['manifest']['population_count']:,}. First 500 sorted keys in each month, not representative random sample. SHA-256: {b['manifest']['sha256']}.",
        f"Split by seeded shuffle: {b['split']['train']} train, {b['split']['calibration_screened']} calibration, {b['split']['test_screened']} test after structural screening. Target corruption rate: {pct(b['rate'])}; schema corruption necessarily affects all rows.", "",
        "Clean alert rate is an **unadjudicated false-alarm proxy** on screened real records. Screening uses hard rules, so hard-rule FPR is optimistic. Each test injects one issue type at a time; labels are positions replaced/modified by injector. Real unresolved anomalies in noninjected rows are not guaranteed false positives. Calibration selection uses recall − 2×clean alert rate with 0.02 rule preference; never select on test.",
        "","## Real raw-data findings (snapshot signals)","",
        "| Field | Missing count |","|---|---:|"]
    bb.extend(f"| {k} | {v} |" for k,v in b["profile"]["null_counts"].items())
    bb+=["","| Signal | Rows flagged | Example (redacted) |","|---|---:|---|"]
    for k,v in b["profile"]["rule_signal_counts"].items():
        ex=b["profile"]["examples"].get(k,{})
        bb.append(f"| {k} | {v} | {ex.get('request_key_hash','—')}: {ex.get('reason','—')} |")
    pp=ROOT/"data/population_profile.json"
    if pp.exists():
        pop=json.loads(pp.read_text())
        bb+=["","### Full-year server-side aggregate checks", "",f"NYC API snapshot query at {pop['retrieved_utc']}; live dataset can change.","","| Aggregate | 2023 count |","|---|---:|"]
        bb.extend(f"| {k} | {v if isinstance(v,int) else 'query failed'} |" for k,v in pop["counts"].items())
    bb+=["","## Per-corruption held-out comparison","",
         "| Problem | Detector | Injected / rows | Detected | Detection rate | Clean alert rate | Dirty noninjected alert rate | Rows/s | API USD / 1M rows | Explanation example |",
         "|---|---|---:|---:|---:|---:|---:|---:|---:|---|"]
    for k in b["policy"]:
        for fam,values in b["reports"].items():
            x=next(v for v in values if v["kind"]==k)
            bb.append(f"| {k} | {fam} | {x['injected']}/{x['n']} | {x['tp']} | {pct(x['recall'])} | {pct(x['clean_alert_rate'])} | {pct(x['dirty_noninjected_alert_rate'])} | {x['rows_per_sec']:.0f} | $0 API | {(x['example'] or 'No alert').replace('|','/')} |")
        live=next((v for v in (b["live_llm"] or []) if v["kind"]==k),None)
        if live:
            bb.append(f"| {k} | LLM (smaller batch) | {live['injected']}/{live['n']} | {live['tp']} | {pct(live['recall'])} | {pct(live['clean_alert_rate'])} | N/A | {live['rows_per_sec']:.0f} | {money(live['api_usd_per_million_rows'])} | {live['error'] or 'Model alert; human review'} |")
        else:bb.append(f"| {k} | LLM | NOT RUN | N/A | N/A | N/A | N/A | N/A | N/A | Gemini key/live quota required |")
    if b["matched_small_batch"]:
        bb+=["","Live LLM uses a smaller whole-batch context. Matched-size baseline results in artifacts/b_benchmark.json for fairer comparison."]
    if b.get("live_hybrid"):
        bb+=["","### Live hybrid advisory (matched small batches)","","| Kind | Injected | TP | Recall | Clean alert rate | Rows/s | USD/1M | Calls |","|---|---:|---:|---:|---:|---:|---:|---:|"]
        for x in b["live_hybrid"]:
            if "error" in x:bb.append(f"| Error: {x['error']} | — | — | — | — | — | — | — |");continue
            bb.append(f"| {x['kind']} | {x['injected']} | {x['tp']} | {pct(x['recall'])} | {pct(x['clean_alert_rate'])} | {x['rows_per_sec']:.0f} | {money(x['api_usd_per_million_rows'])} | {x['calls']} |")
    h=b["reports"]["hybrid"];total=sum(x["n"] for x in h);seconds=sum(x["seconds"] for x in h);speed=total/seconds
    bb+=["","## Hybrid end-to-end","",
         f"Selected policy: {', '.join(k+': '+v for k,v in b['policy'].items())}. Offline hybrid detects **{sum(x['tp'] for x in h)}/{sum(x['injected'] for x in h)}** planted row labels across 12 independently corrupted batches; pooled throughput {speed:,.0f} rows/s, zero model API spend.",
         "",
         "This prototype executes both detector families before taking the calibrated winner per check; a production implementation should execute only necessary component checks. Near-duplicate indexing is per batch; distributed dedup needs a customer-keyed state store. A live advisory LLM path is implemented for semantic disputes and a stable sample, but not included in offline numbers.",
         "","## Scale design (within two pages)","",
         f"50 million rows/day = ~579 rows/s average; measured prototype speed {speed:,.0f} rows/s implies ~{50_000_000/speed/3600:.2f} CPU worker-hours/day at benchmark speed, not a capacity SLO. At 10× peak, 5,787 rows/s; parallel workers by customer and partition, load-test wide batches and hot customers. Batch/partition within an arriving customer schema; schema contract, nullability and per-customer empirical profile versioning. Quarantine structural defects and emit review-only semantic candidates; never silently drop valid dashboard rows.",
         "",
         "Use streaming hashes for exact duplicates across partitions and a TTL keyed by customer/location/time for near duplicates. Profile rare categories, learn per-customer baselines from approved clean historical samples, monitor drift, and alert on groups not individual nulls. Reject unknown schemas until mapped. Alert with check/version, counts, sample redacted evidence, confidence, severity and affected dashboard metric. Keep PII local; redact or block before any model call on real customer data.",
         "",
         "At 0.1% sampling, 50,000 rows/day; with 20 rows per LLM request that's 2,500 calls/day. At 1%, 25,000 calls/day. Actual paid cost = calls × measured mean token cost; token prices/quota are configurable, not assumed free. Only enable LLM after matched-size measured benefit on labelled review sets. Cap per-customer daily calls; backpressure/degrade to cheap checks. Track latency, queue lag, human review precision, escalation volume and unit cost.",
         "","Limitations: sampled raw profile, injected corruption patterns can be easier than real defects, clean FPR proxy, no exhaustive adjudication of semantic issues/names, short in-host throughput rather than laptop benchmark; external Gemini metrics pending unless a live run above supplies them."]
    (ROOT/"RESULTS_B.md").write_text("\n".join(bb)+"\n")
    dm=["# Decision matrix","", "| Component | Choice | Evidence / justification |","|---|---|---|",
        "| A: plain-language extraction | Hybrid (rule + optional LLM confirmation) | "+str(a["parser"]["status_correct"])+"/"+str(a["parser"]["cases"])+" expected ready/clarify outcomes; LLM benefit unproven, confirmation required |",
        "| A: input eligibility, rounding, slabs, rebates, surcharge | Rule | Exact local fixture comparisons and repeat runs in RESULTS_A.md; auditable ledger |",
        "| A: change management | Hybrid (LLM candidate + human review + rule gate) | Stale-law failures detected by fixture gate; no query-time AI required |"]
    for k,f in b["policy"].items():
        x=next(v for v in b["reports"][f] if v["kind"]==k)
        dm.append(f"| B: {k} | {f} | Held-out {pct(x['recall'])} recall, {pct(x['clean_alert_rate'])} clean alert proxy; calibration picked family |")
    dm+=["| B: ambiguous semantic candidates | Hybrid advisory (disabled default) | No verified live benefit yet; only add model review after matched-batch evidence and PII policy |",
         "| B: quarantine and routing | Rule | Explicit severity; preserve raw lineage, prevent invalid data reaching dashboard |",
         "| B: scale/profile | Statistical | Per-customer baseline and empirical drift; no LLM per row |"]
    (ROOT/"DECISION_MATRIX.md").write_text("\n".join(dm)+"\n")
