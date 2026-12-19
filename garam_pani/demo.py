"""Synthetic examples only; no resident data."""
from copy import deepcopy

def fixture():
    return {
        "slots": [{"id": f"S{i+1}", "start": 360 + i*15, "end": 375 + i*15, "capacity": 4} for i in range(3)],
        "requests": (
            [{"id": f"F{i}", "start": 360, "end": 390, "history": 0} for i in range(1, 4)]
            + [{"id": f"E{i}", "start": 360, "end": 375, "history": 0} for i in range(1, 7)]
            + [{"id": f"L{i}", "start": 390, "end": 405, "history": 0} for i in range(1, 3)]
        )
    }
