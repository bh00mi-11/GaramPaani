# Garam Pani

**Fair, explainable hot-water scheduling for student hostels.** A Winter Hacks project by **Team Oops We Won — Aadi Harale and Bhoomi Gulabani**.

**[Try the public AWS demo](https://preview.d13cmp6d86nrzu.amplifyapp.com/)** · Synthetic residents and capacities · Student and warden role previews

## The problem

Hostel residents need hot water before class, but their available times differ. A warden has only a certain number of **service positions per 15-minute period**. With first-come booking, a flexible student may take the early position another student *must* use, while a later position goes unused.

Students need to know **when they can come or why they cannot fit**. Wardens need a capacity-feasible roster they can inspect, explain and approve. Garam Pani plans access to a scarce shared resource; it does **not** control a geyser, measure water temperature or create more physical supply.

## The idea, through Bhoomi's morning

In the constructed Girls' Hostel example, 11 residents request one of three 15-minute periods, each configured for four simultaneous residents.

| Step | What happens | Why it matters |
| --- | --- | --- |
| **Compare** | First-compatible booking serves **6/11**. Joint optimisation serves **9/11** with the *same* requests and capacity. | Flexible requests move to compatible later positions, leaving early positions for constrained residents. These are planned allocations, not observed showers. |
| **Explain** | Bhoomi is one of two waitlisted residents. **Six requests compete for four positions at 06:00–06:15.** | A free position later cannot help someone whose availability ends at 06:15. The app gives a concrete reason. |
| **Test options** | If Bhoomi agrees to extend her window by 15 minutes, she can be proposed for **06:15–06:30**; the revised draft serves **10/11** without moving existing bookings. A separately tested extra early position also adds one allocation if the warden confirms real capacity. | These are separate alternatives, **not additive gains**. Neither is applied automatically. |
| **Approve** | An independent verifier checks the plan, then the warden publishes a versioned roster. | The student can distinguish a draft proposal from a confirmed slot. |

The Boys' Hostel is independent. Its synthetic example serves **9/9** versus a **6/9** first-compatible baseline; Aadi's proposed slot is **06:15–06:30**. The two hostels do not mix capacity or published versions.

### From request to confirmed slot

```mermaid
flowchart TD
    A["Student enters availability"] --> B["Planner finds complete 15-minute slots"]
    B --> C["Independent availability and capacity checks"]
    C --> D["Warden reviews and publishes"]
    D --> E["Student sees confirmed slot or explained waitlist"]
    B --> F["Shortage reason and tested alternatives"]
    F --> A
```

## How it works

- **Individual allocation:** a Python integer minimum-cost-flow planner maximises feasible bookings first, then applies a defined order for preserving existing assignments, fairness history and time preferences. Residual edges allow it to revisit earlier choices instead of fixing a greedy booking order.
- **Publication gate:** an independent verifier checks one outcome per resident, complete slot duration, availability, capacity, locks and totals. Failed verification blocks a write. Version checks reject stale approvals.
- **Daily fairness and recovery:** the server calculates past-seven-day waitlist history from completed *simulated* days and rotates equal-cost choices. A warden must confirm a cancellation or no-show. Consented replacements use only complete, compatible future periods while other published bookings remain protected.
- **Optional whole rooms:** the Warden view opens a **separate what-if scenario**. Every roommate must fit together in one common period; a room of three consumes **three simultaneous positions**, not one. Bounded exact dynamic programming keeps groups intact. The synthetic Girls' Hostel room scenario serves **11/13 residents in 5/6 rooms**, versus **7/13** under room-entry order. It does not create a second operational roster or include the individual daily recovery workflow.

### Why it matters

Students get a visible slot or an understandable waitlist reason. Wardens can compare plans, assess a measured next step, and publish only after review. The demonstrated scenarios use configured positions more effectively, but **no real hostel pilot, attendance improvement, energy saving or temperature outcome has been measured**.

## Built on AWS

```mermaid
flowchart LR
    A["AWS Amplify Hosting<br/>static student and warden UI"] -->|HTTPS| B["API Gateway HTTP API"]
    B --> C["AWS Lambda<br/>Python planner and verifier"]
    C --> D["Amazon DynamoDB<br/>versioned hostel and session records"]
    E["AWS Secrets Manager<br/>demo coordinator credential"] -.-> C
```

| Service | Its role |
| --- | --- |
| **Amplify Hosting** | Serves the responsive HTML/CSS/JavaScript frontend at the public preview URL. |
| **API Gateway** | Accepts HTTPS requests with configured CORS and throttling. |
| **Lambda (Python 3.12)** | Runs individual and room planning, explanations, tested recommendations, verification and approval rules. |
| **DynamoDB** | Stores hostel-scoped versioned rosters and isolated synthetic demo sessions. Conditional writes reject stale publication; sessions expire with TTL. |
| **Secrets Manager** | Generates the coordinator demo credential for server-side use; it is not committed or bundled into the frontend. |

The infrastructure is defined in [template.yaml](template.yaml). The current public preview was deployed **manually**; a GitHub change alone does not redeploy Amplify or Lambda. The public demo starts a short-lived synthetic session. Student and Warden tabs are **role previews, not real student or staff authentication**.

## Try it yourself

1. Open the [AWS demo](https://preview.d13cmp6d86nrzu.amplifyapp.com/). Aadi's student card shows a *draft* slot.
2. Select **Girls' Hostel** for Bhoomi's waitlist; switch to **Warden** for the **6/11 versus 9/11** Morning Replay and the specific bottleneck.
3. **Find another time** offers Bhoomi a 15-minute availability extension. Accepting it makes a new *draft* for warden approval.
4. In Warden view, choose **Whole rooms** to compare the separate **7/13 versus 11/13** group scenario.
5. **Reset demo session** to start again. Do not enter real resident information.

## Run and verify locally

Python 3.10+ and a browser are sufficient; the Python runtime has no third-party dependencies. The local server stores data in memory.

```bash
python -m garam_pani.local
# Visit http://127.0.0.1:8000
python -m unittest discover -s tests -v
```

For the UI logic smoke test, keep the server running and use Node.js 18+ in another terminal:

```bash
node tests/ui_smoke.cjs http://127.0.0.1:8000
```

The **25 Python tests** cover allocation, stale approvals, hostel and session isolation, daily recovery, independent verification and whole-room constraints, including small exhaustive comparisons. They use synthetic inputs, not field data.

| Path | Purpose |
| --- | --- |
| [web/](web/) | Student and warden screens, replay and room view |
| [garam_pani/engine.py](garam_pani/engine.py) | Individual planner and shortage explanation |
| [garam_pani/recommendations.py](garam_pani/recommendations.py) | Measured next-step options |
| [garam_pani/rooms.py](garam_pani/rooms.py) | All-or-nothing room planner |
| [garam_pani/verification.py](garam_pani/verification.py) | Independent checks |
| [garam_pani/api.py](garam_pani/api.py) | API, publication and DynamoDB storage |
| [template.yaml](template.yaml) | AWS SAM infrastructure |

## Limits

This is a **synthetic scheduling prototype**. It assumes truthful availability, resident consent and warden-confirmed physical capacity. It has no real identity system, sensor-verified attendance, geyser control, reheating model or institutional pilot. Group planning applies only when roommates can share a common period; dedicated room geysers or staggered visits need a different resource model. The project combines established optimisation methods and does not claim a novel algorithm.
