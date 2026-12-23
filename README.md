# Rules vs LLMs — Fire AI take-home
A Python 3.10+ salary-tax and data-quality experiment, built as a reproducible repository with no external package dependencies for the included offline path. It prioritizes correctness, explicit uncertainty and measured cost discipline.

**Status:** runnable offline; initial live Gemini and independent official-calculator checks are acceptance gates, not claimed complete. This is an educational assessment, not tax filing advice.

## Quick start
Unzip and enter the repository directory.
```bash
python reproduce.py
```
This runs unittest, evaluates two tax implementations for 374 profiles × 2 FYs × 2 regimes, evaluates 50 parser descriptions, runs all 12 quality corruptions, and regenerates RESULTS_A.md, RESULTS_B.md, DECISION_MATRIX.md and machine-readable JSON under artifacts/. The 6,000-row NYC sample, its manifest, real server-side aggregate counts and independent tax fixtures are included. No internet or API key required for this mode. Results reflect your host and can vary in latency, not expected tax/seeded injection labels.

Windows: use `py -3 reproduce.py` if `python` is not on PATH.

## Demo
```bash
python app.py tax --fy 2024-25 --text "Annual gross salary 12 lakh, age 35, resident, salary only, no deductions"
python app.py tax --fy 2025-26 --text "Meri salary 8 lakh hai, umar 26, resident, sirf salary, koi deduction nahi"
python app.py tax --fy 2024-25 --text "My CTC is 12 LPA"
python app.py quality --kind near_duplicate --rate 0.1 --max-rows 100
python app.py quality --kind agency_null_spike --rate 0.2 --max-rows 100
```
Tax returns clarification questions or both taxes, recommendation, savings and a clause ledger. For a structured profile, use `--profile data/example_profile.json`. `--method compiled` chooses the offline DSL. Quality returns positional alerts, quarantine indices for hard defects and review indices for advisory defects. The prototype does not silently edit/drop raw data.

## TaxLab web dashboard (Project A)

No frontend build step, Node.js installation or third-party Python package is required.
The existing Python backend serves the frontend directly.

```bash
python server.py
```

Open **http://127.0.0.1:8080/** in your browser. If the port is busy, use
`python server.py --port 8081` and open http://127.0.0.1:8081/.

The **Calculator** view starts with a local example. Choose a financial year and one of the following modes:

| Engine | What actually calculates tax | Model calls at calculation |
|---|---|---|
| Hand-coded rules | Python functions in `project_a/rules.py` | 0 |
| LLM-compiled rules | Restricted JSON interpreted by `project_a/compiled.py` | 0 (one-time compilation is separate) |
| Direct Gemini calculation | Gemini reads `sources.md` and computes taxes itself | 1 for complete raw text; 2 for a confirmed structured profile |
| Compare all three engines | All three independently compute the same confirmed profile | 2 for direct Gemini, plus any separately requested extraction |

For either local engine or comparison, Plain language defaults to Gemini extraction.
It interprets misspellings/Hinglish, normalizes amounts, and proposes evidence-linked
fields for review. Any proposed zero claim is explicitly disclosed; ambiguous salary
basis, age, residency or HRA cannot silently be invented. Click **Review extracted
fields in form**, fix unknown fields, confirm salary-only scope, then calculate.
Choose the offline keyword parser if you want a fully local input path.

For **Direct Gemini calculation**, enter text in Plain language, confirm scope,
enable consent, and click **Ask Gemini to calculate**. It sends raw text and the
source digest to Gemini; neither local tax calculator supplies results. With a
complete description it returns both tax regimes directly; with missing or
contradictory information it returns clarification/review instead. A structure
and arithmetic audit may flag the model output, but never replaces model tax
with a local answer. Compare all three uses one confirmed profile, displays
disagreements and errors, and lets you inspect any successful engine's full trace.

Each result includes a conversational summary, both annual tax amounts, estimated
post-income-tax annual/monthly salary excluding other payroll deductions, and
the calculation ledger. The summary is generated from the selected result's
numbers (not a second LLM call). The original checked-in compiled configuration
is an AI-authored candidate; until a live Gemini candidate is generated, checked,
and manually approved, its provenance remains pending. See compilation below.

The **Benchmark** view reads actual saved Project A metrics from
`artifacts/a_benchmark.json`. Run offline benchmark executes fresh deterministic
tests against frozen fixtures without calling Gemini or overwriting the saved results.
The rule-change sandbox clones the compiled configuration in memory and temporarily
changes the new-regime standard deduction for the selected FY, comparing baseline
and hypothetical outputs without writing any law/configuration files. It uses the
confirmed structured profile in the calculator; switch back to structured input
if using plain language. This is an interview simulation, not actual tax law.

To enable the experimental Gemini engine, set `GEMINI_API_KEY` in your terminal
and restart the server. The API key never enters the browser. Explicit consent is
required to send a profile to Gemini. The frontend exposes token usage and estimated
cost only when prices are configured; it does not invent unavailable live metrics.
An arithmetic-consistent response is not independently verified legal correctness.

### Frontend files

- `frontend/index.html`: responsive calculator, natural-language form, benchmark and temporary rule sandbox.
- `frontend/styles.css`: layout, tables, comparison bars, mobile styling.
- `frontend/app.js`: event handlers, validation, API integration, dynamic rendering and JSON export.
- `frontend/favicon.svg`: local page icon.
- `server.py`: static asset serving and JSON API.
- `tests/test_web.py`: real HTTP integration tests, including mocked Gemini route; no live model calls.

### API routes

- GET / — TaxLab dashboard
- GET /health — health check
- GET /api/options — supported financial years and Gemini availability (never the key)
- POST /tax — profile or text; method rules, compiled, llm, or all. Live methods require allow_llm:true; direct raw text also requires scope_confirmed:true.
- POST /api/extract — text and allow_llm:true; evidence-linked extraction and proposed fields, no tax math.
- GET /api/benchmark — saved Project A benchmark
- POST /api/benchmark/run — rerun Project A offline benchmark with JSON body {}
- POST /api/scenario — temporary standard deduction simulation using structured profile
- POST /quality — existing Project B JSON API (Project B remains CLI/API only)

Example (curl or a REST client):

```bash
curl -H "Content-Type: application/json" -d '{"fy":"2024-25","text":"Gross salary 12 lakh, age 35, resident, salary only, no deductions"}' http://127.0.0.1:8080/tax
```

The server binds to localhost, enforces local Host and same-origin JSON requests,
and is not intended for internet deployment. No user profile is stored by the
web application; downloads are initiated by the user. For real deployment, add
authentication, TLS, security review, rate limits and tax-expert signoff.

To run only the web API tests:

```bash
python -m unittest tests.test_web -v
```
Optional browser smoke test (install Playwright and its Chromium browser separately):
```bash
python -m tests.browser_smoke
```
The local HTTP tests use explicit fake model outputs, including deliberately different totals to prove the LLM pathway does not substitute local results. Browser smoke execution requires a working Chromium binary; it could not launch in the build environment. No live Gemini response or official calculator check is claimed by those tests.

## External prerequisites — YOU provide these locally
### 1. Gemini free-tier key (required for live experiment)
Create a key in Google AI Studio at https://aistudio.google.com/apikey, subject to your region/account free-tier quota. **Do not paste secret values into chat or commit them.** The app uses no dependency beyond standard-library HTTP, JSON and environment variables. In PowerShell:
```powershell
$env:GEMINI_API_KEY = "<your key>"
$env:GEMINI_MODEL = "gemini-3.5-flash-lite"
# Set the rates applicable to your model/paid plan if reporting USD scaling:
$env:GEMINI_INPUT_USD_PER_M = "<USD per million input tokens>"
$env:GEMINI_OUTPUT_USD_PER_M = "<USD per million output tokens>"
python reproduce.py --live-a --llm-cases 12 --live-b --llm-batch 60
```
In bash use `export GEMINI_API_KEY='...'` etc. If your model is unavailable set GEMINI_MODEL to a supported free-tier model. Quota/rate errors are recorded, not disguised as wrong tax answers or fake detection results. The above is a limited live run; for all scenarios use:
```bash
python reproduce.py --live-a --llm-cases 0 --live-b --llm-batch 60 --live-hybrid
```
Full A is 1,496 query-time model calls, plus 20 repeats; B is 13 review batches plus optional 13 hybrid advisory batches. This may exceed the free tier; run in quota windows or explicitly report partial coverage. Do not claim partial results are full-suite. Live runs re-generate reports; copy results before overwriting if comparing runs. No API key means offline reports have N/A model metrics.

Compile a Gemini candidate once, not per request:
```bash
python app.py compile --out artifacts/gemini_candidate.json
python app.py validate-candidate artifacts/gemini_candidate.json
```
Review source clauses and diff against project_a/compiled_rules.json. Never execute arbitrary model Python. The command below activates only a candidate that passes the frozen fixture gate, after you explicitly attest to having reviewed it. It does not attest to independent official-calculator verification.
```bash
python app.py approve-candidate artifacts/gemini_candidate.json --reviewed
python reproduce.py
```
Restart the server after approval. Do not run approval until you have manually reviewed the generated configuration. Prompt-based extraction: `python app.py extract --text "Meri salary 9 lakh hai"` proposes evidence-linked values, requires confirmation and does not calculate.

Try the independent direct raw-text calculation via the CLI (the flag affirms salary-only eligibility, and sends the input to Gemini):
```bash
python app.py tax --method llm --fy 2024-25 --confirm-scope --text "Annual gross salary 12 lakh, age 35, resident, salary only, no deductions"
```

### 2. Official tax calculator (30 manual comparisons)
Use https://www.incometax.gov.in/iec/foportal/income-tax-calculator (via Quick Links if the help page redirects). Select Income Tax Act 1961, AY 2025-26, age/residency, advanced calculator where needed. For each of 30 frozen cases in data/official_calculator_checks.csv, enter annual gross salary and eligible claim amounts using the profile_json and source digest. If the UI requests already-net/exempt values, enter the correct intermediate value from the rule ledger and note it. Record official old and new amounts after cess/rounding, screenshot or reference, and checked date. Do not fill with local oracle results. If a case uses a limitation of the calculator, document and select another frozen case with the same field columns. Rerun reproduce.py to update matched counts; investigate differences and do not alter expected results blindly.

### 3. Private GitHub repo
Create a private repo in your own account and share only with hiring team. This project has not been published and no GitHub credentials are required. Inspect AI_USAGE.md, read the code and run tests first. Then:
```bash
git init
git add .
git commit -m "Implement rules vs LLM evaluation"
git branch -M main
git remote add origin <your-private-repository-url>
git push -u origin main
```
Never commit .env, API keys, private user data or credentials. Add proof of official verifications and live result JSON before submission.

## Repository map
```
project_a/
  sources.md         official versioned law digest
  model.py           validated annual salary profile and rounding
  oracle.py          independent piecewise reference using rational arithmetic
  generate_cases.py  frozen test generation
  rules.py           hand-coded Decimal tax
  compiled.py        restricted DSL interpreter
  compiled_rules.json  ChatGPT-authored versioned candidate
  llm.py             Gemini query-time tax and rule compilation
  parser.py          safe extraction / clarification
  benchmark.py       accuracy, auditability, latency, cost, drift
project_b/
  download.py        official NYC snapshot downloader
  population.py      server-side full-year aggregate profile
  checks.py          rules, statistical profiles, live LLM reviewer
  inject.py          12 seeded corruptions
  benchmark.py       split, calibration, test and hybrid pipeline
data/                fixtures, manifest, real NYC sample, official check worksheet
tests/               regression and corruption tests
artifacts/           machine-readable results
app.py               CLI
server.py            local API
reproduce.py         one-command experiment
RESULTS_A.md, RESULTS_B.md, DECISION_MATRIX.md, AI_USAGE.md
```

## Refresh source data
Snapshot is frozen so offline comparisons reproduce. Optional network refresh (will change subsequent numbers):
```bash
python -m project_b.download --per-month 500
python -m project_b.population
python reproduce.py
```
The NYC source publishes numeric coordinates as strings in JSON; adapter normalizes them according to API schema; the injector reintroduces a type drift explicitly. Snapshot uses first 500 sorted keys per month, not a representative sample. Profile missing fields and anomaly signals separately; many missing values are legitimate. The full-year query includes aggregate counts, not a complete locally downloaded year. B's baseline is real screened data, not independently human-adjudicated clean data. A rule-selected hybrid uses held-out test data only for reporting.

## Design/defence
- Why no LLM final tax? Explicit arithmetic has stable business rules, requires exact audited outputs, and has zero model cost. A model is helpful for free-text extraction but should never infer missing eligibility.
- Why DSL? Versioned data changes independently of the interpreter; no arbitrary generated code runs. New fiscal year cannot silently replace old policy.
- Why statistical null rate? Normal missing rates vary by agency, so fixed universal thresholds can miss group anomalies or create false alerts.
- Why not LLM every row? Schema, types, chronology and duplicate checks are deterministic; review rare ambiguous text only when a controlled experiment demonstrates value.
- What breaks on a new customer? Schema, vocab, location baseline and null-rate assumptions require customer-specific configuration; retain versioned contracts, calibration, state and privacy.
- What still needs work? Live Gemini scores, official verification, human review of compiled DSL, true semantic clean labels, measured laptop/production throughput, varied corruption severity and cross-batch duplicates. No benchmark is customer production validation.
