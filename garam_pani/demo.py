"""Synthetic examples only; no resident data."""

def fixture():
    return {
        "slots": [{"id": f"S{i+1}", "start": 360 + i*15, "end": 375 + i*15, "capacity": 4} for i in range(3)],
        "requests": (
            [{"id": f"F{i}", "start": 360, "end": 390, "history": 0} for i in range(1, 4)]
            + [{"id": f"E{i}", "start": 360, "end": 375, "history": 0} for i in range(1, 7)]
            + [{"id": f"L{i}", "start": 390, "end": 405, "history": 0} for i in range(1, 3)]
        )
    }


# Independent service inventories. IDs are local to their hostel.
HOSTELS = {
    "boys": {"id": "boys", "name": "Boys’ Hostel", "block": "Block A",
             "student": {"id": "F1", "name": "Aadi"}},
    "girls": {"id": "girls", "name": "Girls’ Hostel", "block": "Block B",
              "student": {"id": "E5", "name": "Bhoomi"}},
}


def hostel_fixture(hostel_id):
    plan = fixture()
    if hostel_id == "boys":
        # Nine requests, all feasible when allocated jointly.
        plan["requests"] = [r for r in plan["requests"] if r["id"] not in {"E5", "E6"}]
    return plan
