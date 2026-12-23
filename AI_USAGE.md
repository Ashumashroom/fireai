# AI usage disclosure

ChatGPT was used to read the assignment, retrieve official-source links and the public NYC API snapshot, design the two experiments, write the initial implementation, independent reference fixture generator, parser, detector families, tests, CLI/API, and benchmark/report generation. The workspace ran the tests and benchmarks. Source code and results should be personally reviewed before submission; the candidate must be able to explain and modify everything during the interview.

## One concrete mistake and correction
The initial preventive-health-check implementation allocated the shared ₹5,000 limit to self/family before considering whether that group's ₹25,000/₹50,000 limit was already full. This could leave an eligible parents' preventive check undeducted. During code review the overlap between the group cap and the shared cap was caught. Both the independent reference and deterministic engines now constrain the allocation by each group's remaining capacity; the test suite includes a specific preventive-cap test. A second review corrected the assumed senior self cap for nonresident individuals: automatic age-based senior status depends on residency. The initial fixture oracle shared that assumption, demonstrating why agreement between AI-written code and AI-written fixtures cannot replace official-calculator checks and human review.

## Distinguish model roles
- ChatGPT authored the checked-in restricted JSON candidate using the official rule digest. It was fixture-tested, not human reviewed.
- Gemini query-time tax, one-time Gemini compilation, free-text extraction and data-quality LLM reviewer have actual provider integration. They have not been live-tested in the initial environment because no API key was provided.
- No human teammate or external code repository used. No fabricated model benchmark, official calculator result or amendment timing. The 30-case official cross-check worksheet is unfilled until independently checked.

A final CLI smoke test also exposed a real parsing bug: "12 lakh" was recognized as numeric 12 but the unit expansion accepted "lac" and "LPA", not "lakh". The tax could therefore silently return zero. The unit mapping was fixed, tests now assert numeric values for lakh, decimal lakh, LPA, crore and monthly amounts (not just clarification status), and the CLI/API example was re-tested against the known ₹71,500 FY24 new-regime example.


## Frontend iteration
ChatGPT generated a visual concept for the local TaxLab dashboard and implemented
the HTML/CSS/JavaScript and localhost API routes. HTTP integration tests exercise
the two deterministic methods, both years, clarification, validation, mocked Gemini,
benchmark retrieval and fresh run, cross-origin rejection and nonpersistent
rule changes. The connected browser and local Chromium binary were unavailable
in the execution environment, so rendered browser/mobile QA remains pending.
This does not replace live Gemini or official calculator verification.

## Three-engine frontend iteration
ChatGPT connected the direct Gemini raw-text calculation (one call, supplied rule digest,
no local tax calculation), Gemini extraction with an explicit review, the existing
hand-coded and compiled engines, and side-by-side three-engine comparison. User-facing
explanations are rendered from the chosen result rather than obtained by a second
generative call. Tests use explicit fake model outputs, including intentionally incorrect
tax totals to verify they are flagged rather than replaced. A CLI approval command requires
the user's explicit human review attestation and the fixture gate before activating a
Gemini-generated rule candidate. No live Gemini tax accuracy or human approval is claimed.
