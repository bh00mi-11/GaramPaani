"""Bounded, independently simulated next-step options for the warden."""
from .engine import alternatives, capacity_advisor


def recommend(plan, result, selected_id):
    if not result["waitlisted"]:
        return {"status": "all_allocated", "options": []}
    # Examine up to three bottleneck periods and one waitlisted resident.
    # The full capacity advisor remains available for deeper exploration.
    ids = list(dict.fromkeys(sid for b in result["bottlenecks"] for sid in b["slots"]))[:3]
    options = []
    if ids:
        candidates = capacity_advisor(plan, slot_ids=ids)["options"]
        best = next((o for o in candidates if o["gain"] > 0), None)
        if best:
            options.append({"kind": "capacity", **best})
    waiting = [rid for rid, sid in result["assignments"].items() if sid is None]
    target = selected_id if selected_id in waiting else sorted(waiting)[0]
    opts = alternatives(plan, target, max_steps=2)
    if opts:
        options.append({"kind": "availability", "student_id": target, **opts[0]})
    return {"status": "options" if options else "no_tested_gain", "options": options,
            "capacity_slots_tested": len(ids), "availability_resident": target}
