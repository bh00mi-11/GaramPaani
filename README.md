# Garam Pani

**Explainable, adaptive hot-water allocation for student hostels.** Winter Hacks 2026.

Garam Pani jointly assigns 15-minute service positions to residents inside their confirmed availability. When compatible positions are scarce, the optimiser explains the shortage and tests targeted capacity or time-window interventions; a warden approves a versioned schedule. It does not control geysers, guarantee water temperature, measure electrical safety, or claim energy savings.

## Run locally

Requires Python 3.10+ and a browser. No application dependency installation is required.

```bash
python -m garam_pani.local
```

Open http://127.0.0.1:8000. The local version uses in-memory storage and synthetic IDs only. Restart the server to clear the published roster.

### Demo

1. Optimise the synthetic 11-resident example. FCFS places six residents; exact allocation places nine. The early group has six requests and four compatible positions.
2. Run the capacity advisor. One extra early service position serves one more resident; an extra middle or late position does not help.
3. Select a waitlisted student and find an alternative. A suggestion is not a booking until consent, a new preview and approval.
4. Approve the original roster, then simulate an exam change. One existing resident moves and another gains a slot, increasing coverage to ten.
5. Review the new plan before publishing. Stale approvals are rejected.

## Technical design

Single-dependency-free Python engine uses integer minimum-cost flow with residual reverse edges. Integer weights enforce lexicographic order: unmet requests, disruptions, recent deprivation, displacement, preferred time. Alternating residual reachability identifies shortage witnesses from the chosen maximum matching. The capacity advisor runs the same solver under isolated scenario changes. Alternative finder is intentionally conservative: only suggests extensions that increase coverage **without moving any existing reservation**.

The warden can edit capacity, availability and historical waitlist counts. Student view is a synthetic role preview, **not real per-student authentication**. History is applied by the engine; the current UI accepts historical counts manually. Automatic day-finalisation and real role-based access remain future work.

```text
Browser -> API Gateway HTTP API -> Lambda (Python)
                                     |
                                     +-> DynamoDB current roster (conditional version write)
```

- Local server: `garam_pani/local.py` with the same backend dispatcher.
- Allocation: `garam_pani/engine.py`.
- Lambda + conditional publication: `garam_pani/api.py`.
- Synthetic fixture: `garam_pani/demo.py`.
- Static responsive browser client: `web/` (HTML/CSS/JS; no build dependency).

## Tests and reproducible benchmark

```bash
python -m unittest discover -s tests -v
python benchmark.py
```

Six automated test methods cover allocation, repair, fairness, locks, invalid/empty input, stale approvals, token checks and 150 seeded exhaustive-oracle comparisons. A local HTTP smoke test verified static serving, generation, capacity advisor, approval and retrieval. JavaScript syntax was checked; end-to-end browser automation was not completed because the environment lacks a working browser executable.

Measured results on **synthetic** inputs only, from `benchmark_results.json` (seed 2026):

| Method | Assigned requests / 280 | Waitlisted >2 days | Worst missed days |
|---|---:|---:|---:|
| FCFS | 152 | 18 | 7 |
| Exact without memory | 180 | 14 | 7 |
| Garam Pani | 180 | 18 | 5 |

Fairness memory reduces worst-case repeated exclusion on this sequence, but does not improve the >2-day metric compared with exact allocation without memory. Do not claim universal fairness improvement. The exam-change example ties full exact rebuild at one disruption; the objective protects stable assignments, but not every case improves them. Tests and simulations are not a hostel pilot.

## AWS deployment (not yet deployed)

Includes a proposed SAM template for Python 3.12 Lambda, HTTP API and DynamoDB, plus Amplify Hosting build configuration for the static client. AWS deployment and IAM/runtime behaviour have not yet been verified. A real AWS account and authorised deployment are required. Do not set public frontend variables containing secrets.

1. Create/attach the Amplify Hosting application to this repository (the build specification serves `web/`). Obtain the assigned HTTPS frontend origin.
2. Install AWS CLI and AWS SAM CLI locally, configure authorised credentials, and select the intended region.
3. Generate a random coordinator token and keep it private. Run `sam build` then `sam deploy --guided`, using the exact HTTPS frontend origin and the token as stack parameters. The token is a demo-only shared secret, held in the Lambda environment; production should use proper identity and least-privilege roles.
4. Open the Amplify site, expand **Backend connection**, paste the stack's API URL and coordinator token, then connect. Token is held in browser memory only.
5. Run the full demo against AWS; verify that `GET /rosters/current` returns the approved version. Confirm actual AWS deployment before claiming it in the submission. Remove the test stack when no longer needed.

## Evidence and limits

Indian hostel hot-water access issues are reported in [Times of India](https://timesofindia.indiatimes.com/city/indore/hostels-set-bizzarre-rules/articleshow/56701598.cms) and [Punekar News](https://www.punekarnews.in/pune-university-girls-hostel-students-demand-action-over-irregular-water-and-electricity-supply/). The [LPU residential services page](https://dev.lpu.in/student-services/residence.php) describes winter geyser operating hours. These sources do not establish product adoption or quantify scheduling-specific losses.

The MVP is a single synthetic planning session, equal-duration service positions, manual capacity approval and future-slot repair. It does not yet model physical reheating, live attendance, recurring dates automatically, real student access control, or a complete audit history. No underlying scheduling algorithm is claimed to be novel.
