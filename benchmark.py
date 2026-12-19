"""Reproducible simulation. No real residents or measured hostel outcomes."""
from copy import deepcopy
import json
import random
from garam_pani.demo import fixture
from garam_pani.engine import solve, fcfs, with_previous

SEED = 2026

def daily_plan():
    rng = random.Random(SEED)
    slots = [{"id": f"S{i+1:02}", "start": 360+15*i, "end": 375+15*i,
              "capacity": 3 if i<4 else 2} for i in range(12)]
    requests = []
    for i in range(40):
        if i < 14:
            start, end = 360, 390
        else:
            left = rng.randint(0, 9)
            start, end = 360+15*left, 360+15*min(12, left+rng.randint(1,3))
        requests.append({"id": f"R{i+1:02}", "start":start, "end":end, "history":0})
    rng.shuffle(requests)
    return {"slots":slots,"requests":requests}


def compare_days():
    base = daily_plan()
    output = {}
    for method in ["FCFS", "Exact without memory", "Garam Pani"]:
        missed = {r["id"]:0 for r in base["requests"]}
        daily = []
        for day in range(7):
            p = deepcopy(base)
            for r in p["requests"]:
                r["history"] = missed[r["id"]] if method=="Garam Pani" else 0
            # Deterministic synthetic day-varying capacity.
            p["slots"][day % 4]["capacity"] = 2 if day % 2 else 3
            result = fcfs(p) if method=="FCFS" else solve(p)
            for rid,sid in result["assignments"].items():
                if sid is None: missed[rid] += 1
            daily.append(result["served"])
        output[method] = {"daily_served":daily, "assigned_requests":sum(daily),
                          "total_requests":7*len(base["requests"]),
                          "students_waitlisted_more_than_twice":sum(n>2 for n in missed.values()),
                          "max_missed_days":max(missed.values())}
    return output

def main():
    p = fixture()
    x = solve(p)
    changed = with_previous(p,x["assignments"])
    next(r for r in changed["requests"] if r["id"]=="E4").update(start=390,end=405)
    rebuild = deepcopy(changed)
    for r in rebuild["requests"]: r.pop("previous",None)
    full = solve(rebuild)
    repaired = solve(changed)
    moves = sum(sid is not None and full["assignments"][rid]!=sid for rid,sid in x["assignments"].items())
    return {"synthetic":True,"seed":SEED,"example":{
        "fcfs_served":fcfs(p)["served"],"exact_served":x["served"],"requests":x["total"],
        "bottleneck_deficit":x["bottlenecks"][0]["deficit"],"repaired_served":repaired["served"],
        "minimal_disruption_movements":repaired["movements"],"full_rebuild_movements":moves},
        "seven_day_experiment":compare_days()}

if __name__=="__main__":
    print(json.dumps(main(), indent=2))
