"""Independent publication gate: no dependency on the flow solver."""
from collections import Counter


class VerificationError(Exception):
    """A generated roster failed independent verification."""


def verify(plan, result, *, previous=None, released=None, accepted=None, clock=None):
    """Validate feasibility, reported totals and (when relevant) recovery consent.

    This is a feasibility certificate, not an independent optimality proof.
    The caller supplies prior published assignments and consent on recovery.
    """
    requests, slots = plan["requests"], plan["slots"]
    residents = {r["id"]: r for r in requests}
    inventory = {s["id"]: s for s in slots}
    if not isinstance(result, dict):
        raise VerificationError("Missing roster result.")
    assignments = result.get("assignments")
    complete = (isinstance(assignments, dict)
                and len(residents) == len(requests)
                and len(inventory) == len(slots)
                and set(assignments) == set(residents))
    if not complete:
        raise VerificationError("Every resident must have exactly one outcome.")
    known = all(sid is None or isinstance(sid, str) and sid in inventory
                for sid in assignments.values())
    if not known:
        raise VerificationError("Unknown or invalid assigned slot.")
    counts = Counter(sid for sid in assignments.values() if sid is not None)
    capacity = all(type(s["capacity"]) is int and 0 <= counts[s["id"]] <= s["capacity"]
                   for s in slots)
    window = all(sid is None or (residents[rid]["start"] <= inventory[sid]["start"]
                 and inventory[sid]["end"] <= residents[rid]["end"]
                 and inventory[sid]["end"] - inventory[sid]["start"] == 15)
                 for rid, sid in assignments.items())
    closed = all(sid is None or not inventory[sid].get("closed")
                 or residents[rid].get("locked") and residents[rid].get("previous") == sid
                 for rid, sid in assignments.items())
    locks = all(not r.get("locked") or assignments[r["id"]] == r.get("previous") is not None
                for r in requests)
    served = sum(counts.values())
    reported = result.get("slots", [])
    if not isinstance(reported, list) or any(not isinstance(s, dict) or not isinstance(s.get("id"), str) for s in reported):
        raise VerificationError("Malformed per-slot totals.")
    reported_counts = {s["id"]: s.get("assigned") for s in reported}
    moves = sum(r.get("previous") is not None and r["previous"] != assignments[rid]
                for rid,r in residents.items())
    summary = (result.get("served") == served and result.get("total") == len(residents)
               and result.get("waitlisted") == len(residents) - served
               and len(reported) == len(slots)
               and reported_counts == {sid: counts[sid] for sid in inventory}
               and result.get("movements") == moves)
    checks = [
        {"label": "One outcome per resident", "passed": complete},
        {"label": "Capacity limits respected", "passed": capacity},
        {"label": "Availability & 15-minute duration respected", "passed": window},
        {"label": "Closed slots and booking locks respected", "passed": closed and locks},
        {"label": "Allocation totals reconcile", "passed": summary},
    ]
    if previous is not None:
        kept = (released in previous and released not in assignments
                and set(assignments) == set(previous) - {released}
                and all(assignments.get(rid) == sid for rid, sid in previous.items()
                        if rid != released and sid is not None))
        new = {rid: sid for rid, sid in assignments.items()
               if sid is not None and previous.get(rid) is None}
        consent = {o["student_id"]: o["slot_id"] for o in accepted or []}
        consent_ok = new == consent
        future = type(clock) is int and all(inventory[sid]["start"] > clock for sid in new.values())
        checks.extend([
            {"label": "Remaining published bookings preserved", "passed": kept},
            {"label": "Only consented replacements; full future slots", "passed": consent_ok and future},
        ])
    failed = [c["label"] for c in checks if not c["passed"]]
    if failed:
        raise VerificationError("Publication blocked: " + "; ".join(failed))
    return {"passed": True, "checks": checks, "scope": "recovery" if previous is not None else "roster"}
