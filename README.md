# Garam Pani

**Explainable, adaptive hot-water allocation for student hostels.** Winter Hacks 2026.

Garam Pani supports two independent synthetic college hostels. It jointly assigns 15-minute service positions to residents inside their confirmed availability. When compatible positions are scarce, the optimiser explains the shortage and tests targeted capacity or time-window interventions; a warden approves a versioned schedule. It does not control geysers, guarantee water temperature, measure electrical safety, or claim energy savings.

## Run locally

Requires Python 3.10+ and a browser. No application dependency installation is required.

```bash
python -m garam_pani.local
```

Open http://127.0.0.1:8000. The local version uses in-memory storage and synthetic identities only. Restart the server to clear both published rosters. No real college, student or institution data is represented.

### Demo (two connected hostel views)

| Campus residence | Example student | Initial allocation (synthetic) |
|---|---|---|
| Boys’ Hostel / Block A | Aadi (F1) | 9 of 9 served; Aadi proposed at 06:15–06:30 |
| Girls’ Hostel / Block B | Bhoomi (E5) | 9 of 11 served; Bhoomi initially waitlisted |

1. Open the Student view. Aadi has a proposed 06:15–06:30 slot. Switch to Warden and approve the boys’ roster; the Student view now displays *Published allocation*.
2. Switch to Girls’ Hostel. Bhoomi sees a specific bottleneck: six requests need four compatible positions. Its capacity and roster are separate from the boys’ hostel.
3. Try **Find another time**. Extending Bhoomi’s availability by 15 minutes admits her at 06:15–06:30 in the original example without moving existing bookings. Accept produces a draft, not a published booking.
4. To demo the capacity advisor and original repair, select Girls’ Hostel → Warden → **Load sample inputs**. The unmodified scenario places six residents with initial FCFS and nine with exact allocation. One extra early position serves one more resident; an extra middle or late position does not help. If the roster has already been published, the repair baseline can differ.
5. Approve the original girls’ roster and simulate an exam change. In the fresh original example, coverage rises to ten with one previously assigned resident moved. Review before publishing.
6. Switch back to the boys’ hostel: its approved version and assignments have not changed.

Switching between hostels preserves session drafts in browser memory; refreshing loads the latest server-published roster. **Load sample inputs** deliberately replaces the selected hostel’s current draft, not its published record. The student and warden tabs are role previews, not security boundaries.

## Technical design

Single-dependency-free Python engine uses integer minimum-cost flow with residual reverse edges. Integer weights enforce lexicographic order: unmet requests, disruptions, recent deprivation, displacement, preferred time. Alternating residual reachability identifies shortage witnesses from the chosen maximum matching. The capacity advisor runs the same solver under isolated scenario changes. Alternative finder is intentionally conservative: only suggests extensions that increase coverage **without moving any existing reservation**.

The warden can edit capacity, availability and historical waitlist counts. Student view is a synthetic role preview, **not real per-student authentication**. History is applied by the engine; the current UI accepts historical counts manually. Automatic day-finalisation and real role-based access remain future work.

```text
Browser -> API Gateway HTTP API -> Lambda (Python)
                                     |
                                     +-> DynamoDB hostel#boys / hostel#girls (independent version writes)
```

- Local server: `garam_pani/local.py` with the same backend dispatcher.
- Allocation: `garam_pani/engine.py`.
- Lambda + conditional publication: `garam_pani/api.py`.
- Synthetic fixture and named profiles: `garam_pani/demo.py`.
- Hostel-scoped API: `/hostels/{boys|girls}/demo`, `/hostels/{boys|girls}/rosters/current`, and POST `/hostels/{boys|girls}/rosters/{generate|repair|what-if|alternatives|approve}`. `GET /hostels` lists the supported demo hostels. Unscoped or unknown-hostel roster routes return 404.
- Both storage implementations key reads and conditional writes by hostel. The existing DynamoDB string partition key `pk` is retained; legacy `current` records are not migrated.
- Static responsive browser client: `web/` (HTML/CSS/JS; no build dependency).

## Tests and reproducible benchmark

```bash
python -m unittest discover -s tests -v
python benchmark.py
```

Eight automated test methods cover allocation, repair, fairness, locks, invalid/empty input, stale approvals, token checks, hostel isolation, the two student examples, and 150 seeded exhaustive-oracle comparisons. The UI logic smoke test uses a small DOM stub against the actual local HTTP service. It checks role and hostel switching, alternative acceptance and independent publication; it does not test actual browser rendering. JavaScript syntax and YAML parsing were checked.

In another terminal with a **fresh** local server (Node.js 18+):

```bash
node tests/ui_smoke.cjs http://127.0.0.1:8000
```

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
4. Open the Amplify site, expand **Backend connection**, paste the stack's API URL and coordinator token, then connect. Token is held in browser memory only. Optionally configure the Amplify build environment variable `GARAM_PANI_API_URL` with the **public API URL only** and trigger a rebuild. The build script generates `web/config.js`; never put the coordinator token in Amplify build variables or commit it.
5. Run the read-only cloud connection/preview check: `python scripts/smoke_aws.py --url https://YOUR_API_ID.execute-api.YOUR_REGION.amazonaws.com` (prompts privately for the token). Then approve through the UI and verify both hostel-scoped `GET /rosters/current` responses independently.
6. Confirm actual AWS deployment and end-to-end operation before claiming AWS usage in the submission. Remove the test stack when no longer needed.

The same Lambda handles both hostels. DynamoDB stores `pk=hostel#boys` and `pk=hostel#girls` separately with independent conditional versions. No schema change is needed from the initial template. Only GetItem/PutItem permissions on the roster table are requested by the SAM function. AWS CLI, SAM validation/deployment, and live DynamoDB were not available in the build environment; YAML syntax was checked locally, not cloud provisioning.

## Evidence and limits

Indian hostel hot-water access issues are reported in [Times of India](https://timesofindia.indiatimes.com/city/indore/hostels-set-bizzarre-rules/articleshow/56701598.cms) and [Punekar News](https://www.punekarnews.in/pune-university-girls-hostel-students-demand-action-over-irregular-water-and-electricity-supply/). The [LPU residential services page](https://dev.lpu.in/student-services/residence.php) describes winter geyser operating hours. These sources do not establish product adoption or quantify scheduling-specific losses.

The MVP has one synthetic planning session per hostel, equal-duration service positions, manual capacity approval and future-slot repair. It does not yet model physical reheating, live attendance, recurring dates automatically, real student access control, or a complete audit history. No underlying scheduling algorithm is claimed to be novel.
