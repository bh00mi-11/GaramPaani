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

The warden can edit capacity, availability and historical waitlist counts. Student view is a synthetic role preview, **not real per-student authentication**. Fairness history is calculated from the last seven completed simulated service days on the server. Warden-confirmed day finalisation, consented recovery and rotation of equal-cost choices are implemented; real role-based access and a real calendar/attendance integration remain future work.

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

## Live AWS preview

[Open GaramPaani](https://preview.d13cmp6d86nrzu.amplifyapp.com) (Mumbai, ap-south-1).

**Deployment:** the tested application at Git revision `9dd114b` runs on an Amplify Hosting preview branch, API Gateway HTTP API, Python 3.12 Lambda, and DynamoDB. Amplify reported successful deployment and verification. This is a manual static deployment from the repository files, not automatic GitHub CI/CD.

**Access:** the public AWS preview automatically starts a six-hour synthetic demo session without requiring the coordinator token. Each session has separate DynamoDB keys for each hostel; the browser keeps the signed demo token in session storage. Reset demo session starts a new isolated session, leaving old session records to DynamoDB TTL cleanup. The shared coordinator API still requires its private bearer token. Never enter actual student information or expose the coordinator credential. Public demo sessions are rate-limited by the existing API Gateway settings and limited to 40 slots and residents per request.

### Live cloud verification (19 December 2026)

The actual HTTPS API returned the expected results:
- Invalid/no token: 401; expected CORS origin accepted; backend reported `DynamoStore`.
- Boys: 9/9 served with Aadi (F1) assigned 06:15–06:30. Published boys' roster version 1.
- Girls: 9/11 served and Bhoomi (E5) waitlisted. Tested an alternative (+15 minutes, zero existing moves) and the capacity advisor (+1 early service position = one more resident served). Girls' roster was left unpublished (version 0) for the demo.
- Reading girls' current roster after publishing boys confirmed separate state. Reusing a stale boys' base version returned 409.
- Amplify served the deployed HTML/JS/CSS byte-for-byte and its public API configuration returned HTTP 200.
- Local unit tests remain passing. The cloud smoke checks exercise HTTPS and DynamoDB; full browser visual testing has not yet been completed.

### Deploy or redeploy

The SAM template defines a generated Secret, HTTP API, one Python Lambda, DynamoDB table, and seven-day Lambda log retention. It limits CORS to the selected HTTPS frontend origin, throttles requests, and grants the function only the roster table GetItem/PutItem operations. The generated coordinator credential is managed in Secrets Manager and resolved into the Lambda environment at deployment. This token is demo-only, not real user authentication.

1. Create an Amplify Hosting app and preview branch. Either connect the repository and use `amplify.yml`, or use manual static hosting; obtain the exact HTTPS origin.
2. Install AWS CLI and AWS SAM CLI locally, authenticate with authorised temporary credentials, and choose a region.
3. Run `sam build`, then `sam deploy --guided` with the intended stack name and exact `FrontendOrigin`. The SAM deployment packages the Lambda source into S3. The template creates the secret; do not paste tokens as plaintext parameters.
4. Read `ApiUrl` and `CoordinatorSecretArn` from the stack outputs. With Git-connected Amplify, set `GARAM_PANI_API_URL` to the **public API URL only** and rebuild. For a manual deploy, run `GARAM_PANI_API_URL=https://YOUR_API_ID.execute-api.YOUR_REGION.amazonaws.com node scripts/configure-web.cjs`, zip the contents of `web/` (not the directory itself), and upload to the preview branch. Never commit a deployment-specific generated config or a credential.
5. Run the read-only check: `python scripts/smoke_aws.py --url https://YOUR_API_ID.execute-api.YOUR_REGION.amazonaws.com` (prompts privately for the token). Verify approval and hostel isolation using the synthetic demo.
6. Review resource costs and account credits. Remove the demo when no longer required. The DynamoDB table has explicit Retain policies so delete it separately only after confirming you no longer need its records; the manually created Amplify app and artifact bucket also require separate cleanup. Secrets Manager, storage, API requests and hosting can consume credits or incur charges depending on account plan and usage.

The same Lambda handles both hostels. DynamoDB stores `pk=hostel#boys` and `pk=hostel#girls` with independent conditional versions. The actual CloudFormation deployment used the SAM template with `CodeUri` pointing to the packaged original Lambda files in a private S3 artifact bucket. CloudFormation template validation, change-set creation and successful stack provisioning were verified. Local cfn-lint/cfn-guard were not available.

## Evidence and limits

Indian hostel hot-water access issues are reported in [Times of India](https://timesofindia.indiatimes.com/city/indore/hostels-set-bizzarre-rules/articleshow/56701598.cms) and [Punekar News](https://www.punekarnews.in/pune-university-girls-hostel-students-demand-action-over-irregular-water-and-electricity-supply/). The [LPU residential services page](https://dev.lpu.in/student-services/residence.php) describes winter geyser operating hours. These sources do not establish product adoption or quantify scheduling-specific losses.

The MVP has isolated synthetic planning sessions, a simulated day counter, equal-duration service positions, manual capacity approval and future-slot repair. It does not yet model physical reheating, sensor-verified attendance, automatic real-date scheduling, real student access control, or a complete audit history. No underlying scheduling algorithm is claimed to be novel.


## Daily fairness and attendance recovery

1. Publish a roster in Warden view. The Daily operations panel lets the warden preview a voluntary cancellation before its slot starts, or a confirmed no-show at or after the demo check-in cutoff (five minutes before its slot). A warden must confirm absence; the cutoff is a proposed demo policy that a real hostel would need to communicate. The explicitly simulated clock cannot move backwards after recovery is published.
2. Recovery locks all remaining confirmed reservations and closes elapsed/started slots to new assignments. It offers only compatible, complete future service positions to waitlisted residents. Check each offer only after consent, then confirm and publish the release. Unaccepted offers are not booked. A no-show observed after the slot starts cannot recover that slot's full 15 minutes. There is no automatic absence inference.
3. After recovery starts, regular roster edits are paused; subsequent releases remain possible. Confirm service has ended and all known absences are recorded, then Close day & start next. The server counts remaining unmet requests once, excludes cancelled/no-show residents, clears yesterday's booking locks, restores service inventory and recomputes the next day's draft. The next draft must be approved. Version checks reject duplicate finalisation and stale approvals.
4. Past-seven-day history is computed by the server, not accepted from user-entered counts. Equal-cost choices use a deterministic day-dependent rotation. The primary optimization objectives are unchanged. Removed requests before publication are treated as withdrawn. This is a synthetic day simulator, not institutional authentication or an automated attendance/calendar system.

**Reproducible synthetic check:** 10 identical girls-hostel days, six constrained residents, four compatible early positions. Static no-history/no-rotation allocation serves 90/110 with two residents each waitlisted ten times. The daily lifecycle also serves 90/110; all six constrained residents share the 20 misses (individual counts 2–4, maximum 4). This is a controlled example, not a claim of universal fairness or a real pilot. Run `python -m unittest discover -s tests -v` (15 methods, including daily lifecycle, consent, elapsed-slot rejection, rotation, persistent version and session isolation).

## Judge-facing review and independent publication gate

A concise demo guide, baseline allocation gain, independently checked roster and measured next steps are visible directly on the existing warden screen. No additional tabs, AI services or cloud resources are required. The first sight comparison uses planned allocations, not physical attendance.

The independent verifier (`garam_pani/verification.py`) does not import the flow engine. It checks exactly one outcome per resident, known slots, capacity, availability, duration, closed slots and locks, reconciled allocation/movement totals, and during recovery preservation of remaining bookings and exact consented future replacements. A failed verification returns 422 before any roster write. Five grouped checks appear on normal drafts and seven on published recovery. This proves checked feasibility, not mathematical optimality, actual geyser capacity, or real student identity/consent.

The recommendation engine (`garam_pani/recommendations.py`) tests up to three identified bottleneck periods (+1 service position) and up to a 30-minute extension for one waitlisted resident, using the solver. In the original girls example either an extra early position or a 15-minute extension for Bhoomi independently adds one allocation (9/11 → 10/11) without moving existing draft bookings. These gains cannot simply be added. The capacity option requires a warden confirmation in the interface; student alternatives require accepting a proposed change and then warden approval. Physical capacity and consent are supplied by people in this synthetic demo.

Run `python -m unittest discover -s tests -v` (20 methods, including deliberate invalid solver output blocked before storage and recovery consent/elapsed checks). Run the UI logic smoke test against a fresh local API as described above; it now exercises the comparison, recommendation output, certificate and daily operation controls.

## Optional room-wise planner

Individual student allocation remains the default and the only daily operational roster. Warden → **Whole rooms** opens a separately saved planning scenario. Each room provides its resident count and an agreed common availability window; all its residents must fit together in one complete 15-minute slot. A three-person room consumes three simultaneous service positions, not one. If a hostel instead has a dedicated room geyser, or supports staggered roommate visits, this particular group model is not appropriate; use individual mode or model the distinct resource in a future extension.

The room engine uses **bounded exact dynamic programming** (room index + vector of remaining slot capacities). Ordinary unit-flow allocation can split a group, so it cannot enforce this whole-room constraint directly. Objectives in order: maximise residents served, minimise changes to previously allocated rooms, maximise rooms served, then deterministic ID/time tie-breaking. FCFS baseline uses room entry order and the same indivisible groups. Independent verification checks group completeness, common availability, person-weighted capacity, and totals. Waitlist reasons describe the chosen plan, not a proof that the group can never fit in any alternative.

| Scenario | FCFS residents | Exact residents | Rooms assigned |
|---|---:|---:|---:|
| Boys | 7/11 | 11/11 | 5/5 |
| Girls | 7/13 | 11/13 | 5/6 |

These are constructed synthetic examples, not hostel pilot results. The girls' example leaves R106 (two residents) waitlisted. The small planner supports 1–12 rooms, 1–6 non-overlapping 15-minute slots, up to 12 service positions per slot, and at most 60,000 DP states; if the state budget is exceeded the request is rejected without a misleading optimum. Daily fairness history, real roommate consent and no-show recovery belong to the individual workflow; the room scenario does not provide those features or publish duplicate operational reservations. An institution must select one operational allocation policy for any shared physical inventory. Room scenarios use isolated, versioned storage keys within the existing DynamoDB table; no new AWS resources or schema changes are necessary.

Tests: 25 unit test methods including 50 independent exhaustive room-oracle comparisons, indivisibility, capacity, malformed inputs, version conflicts, independent verification and session/hostel/individual isolation. The local HTTP UI smoke checks the optional room mode and separate save as well as the existing student lifecycle; it is not a real browser visual test.

### Build the room release for existing AWS deployment

From the repository root, after running the tests:
```bash
python scripts/package_release.py --api-url https://r5xgnu7uag.execute-api.ap-south-1.amazonaws.com
```
This creates validated `dist/lambda-room.zip` and `dist/frontend-room.zip` without altering the source configuration. Deploy the Lambda ZIP to the existing engine first, wait for a successful function update, then deploy the frontend ZIP to the existing Amplify preview branch. Verify the new room endpoints and both modes in fresh synthetic sessions. The old deployed preview does not prove these new changes have been deployed.

### Winter morning experience

The student dashboard has a CSS-only sunrise, a steaming mug and a warm campus palette. Proposed and confirmed bookings are visibly distinct; the capacity timeline displays the current plan's allocated and unallocated positions (not live equipment status). A short confetti animation appears only for a newly published student allocation observed during the current browser session, never for a draft, a waitlist, or repeated role switches. Reduced-motion preferences disable the animations.

Wardens can use Morning Replay to toggle between the actual server-provided baseline and exact optimiser results in both individual and room modes. The comparison reuses the same input capacity; labels identify greedy repair when applicable. It hides when a comparable baseline is missing (e.g. recovery). Replay is a read-only comparison, not a claim to animate the solver's internal steps. No external animation dependencies or extra AWS services are required.

Release checks: run the existing 25 Python tests and the updated UI smoke harness (`python -m garam_pani.local` and, in a separate terminal, `node tests/ui_smoke.cjs`). The smoke harness exercises replay, capacity timeline and the confirmation-only confetti trigger in addition to the existing functional flows. Full visual browser validation remains a separate release check. Package both Lambda and frontend using the release command above; deploy the backend before the frontend if upgrading an older release.
