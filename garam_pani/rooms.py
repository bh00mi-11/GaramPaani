"""Bounded exact all-or-nothing room-group allocation.

One room consumes one simultaneous service position per resident during one
common 15-minute window. This is an alternative planning scenario, not a
second roster sharing the individual mode's live inventory.
"""
from collections import Counter
from functools import lru_cache
from .engine import InputError
from .verification import VerificationError

MAX_ROOMS, MAX_SLOTS, MAX_CAPACITY, MAX_STATES = 12, 6, 12, 60000


def fixture(hostel_id):
    rooms = [
        {"id":"R101","size":3,"start":360,"end":390},
        {"id":"R102","size":2,"start":360,"end":375},
        {"id":"R103","size":2,"start":360,"end":375},
        {"id":"R104","size":3,"start":390,"end":405},
        {"id":"R105","size":1,"start":375,"end":390},
    ]
    if hostel_id == "girls":
        rooms.append({"id":"R106","size":2,"start":360,"end":375})
    return {"rooms":rooms, "slots":[{"id":f"S{i+1}","start":360+15*i,"end":375+15*i,"capacity":4} for i in range(3)]}


def _int(x, low, high, name):
    if type(x) is not int or not low <= x <= high:
        raise InputError(f"{name} must be an integer between {low} and {high}.")
    return x


def validate_rooms(plan):
    if not isinstance(plan, dict):
        raise InputError("Room plan is required.")
    rooms, slots = plan.get("rooms"), plan.get("slots")
    if not isinstance(rooms,list) or not 1 <= len(rooms) <= MAX_ROOMS:
        raise InputError(f"Enter 1–{MAX_ROOMS} rooms.")
    if not isinstance(slots,list) or not 1 <= len(slots) <= MAX_SLOTS:
        raise InputError(f"Enter 1–{MAX_SLOTS} slots.")
    def ident(row, used, label):
        if not isinstance(row,dict) or not isinstance(row.get("id"),str) or not row["id"].strip() or len(row["id"])>32 or row["id"] in used:
            raise InputError(f"Each {label} needs a unique ID (1–32 characters).")
        used.add(row["id"])
        return row["id"]
    clean_rooms, clean_slots = [], []
    used = set()
    for r in rooms:
        rid = ident(r,used,"room")
        start = _int(r.get("start"),0,1439,"Availability start")
        end = _int(r.get("end"),1,1440,"Availability end")
        if end <= start: raise InputError("Room common availability must end after it starts.")
        clean_rooms.append({"id":rid,"size":_int(r.get("size"),1,MAX_CAPACITY,"Residents"),"start":start,"end":end})
    used = set()
    for s in slots:
        sid = ident(s,used,"slot")
        start = _int(s.get("start"),0,1439,"Slot start")
        end = _int(s.get("end"),1,1440,"Slot end")
        if end-start != 15: raise InputError("Every room slot must last 15 minutes.")
        clean_slots.append({"id":sid,"start":start,"end":end,"capacity":_int(s.get("capacity"),0,MAX_CAPACITY,"Capacity")})
    clean_slots.sort(key=lambda s:(s["start"],s["id"]))
    if any(a["end"]>b["start"] for a,b in zip(clean_slots,clean_slots[1:])):
        raise InputError("Room service slots cannot overlap.")
    return {"rooms":clean_rooms,"slots":clean_slots}


def _eligible(r,s):
    return r["start"] <= s["start"] and s["end"] <= r["end"]


def _report(plan, assignments, previous):
    rooms,slots=plan["rooms"],plan["slots"]
    size={r["id"]:r["size"] for r in rooms}
    used=Counter()
    for rid,sid in assignments.items():
        if sid is not None: used[sid]+=size[rid]
    waiting=[]
    for r in rooms:
        if assignments[r["id"]] is None:
            eligible=[s for s in slots if _eligible(r,s)]
            waiting.append({"room_id":r["id"],"size":r["size"],
                            "reason":"no_common_slot" if not eligible else "whole_room_capacity",
                            "eligible":[{"slot_id":s["id"],"free":s["capacity"]-used[s["id"]]} for s in eligible]})
    return {"assignments":assignments,"residents_allocated":sum(size[r] for r,s in assignments.items() if s is not None),
            "residents_total":sum(size.values()),"rooms_allocated":sum(v is not None for v in assignments.values()),
            "rooms_total":len(rooms),"movements":sum(previous.get(rid) is not None and previous[rid]!=sid for rid,sid in assignments.items()),
            "slots":[{**s,"used":used[s["id"]]} for s in slots],"waitlist":waiting}


def solve_rooms(plan, previous=None):
    """Exact DP over room index and remaining simultaneous slot capacities.

    Lexicographic: maximize residents, preserve prior allocated groups where
    possible, maximize number of rooms. Deterministic sorted IDs break ties.
    Bounded state exploration fails closed rather than claiming false optimum.
    """
    previous=previous or {}
    plan=validate_rooms(plan)
    rooms=sorted(plan["rooms"],key=lambda r:r["id"])
    slots=plan["slots"]
    options=[tuple(i for i,s in enumerate(slots) if _eligible(r,s)) for r in rooms]
    states=0
    @lru_cache(None)
    def dp(i, remaining):
        nonlocal states
        states+=1
        if states>MAX_STATES:
            raise InputError("Room scenario exceeds exact solver limits. Use a smaller planning window or fewer rooms.")
        if i==len(rooms):return (0,0,0),()
        r=rooms[i]
        best=None
        for j in (*options[i],None):
            if j is not None and remaining[j]<r["size"]:continue
            nxt=list(remaining)
            if j is not None:nxt[j]-=r["size"]
            score,tail=dp(i+1,tuple(nxt))
            sid=slots[j]["id"] if j is not None else None
            added=(r["size"] if sid is not None else 0,
                   -int(previous.get(r["id"]) is not None and previous[r["id"]]!=sid),
                   int(sid is not None))
            value=tuple(a+b for a,b in zip(added,score))
            if best is None or value>best[0]:best=(value,(sid,)+tail)
        return best
    score, selected=dp(0,tuple(s["capacity"] for s in slots))
    return _report(plan,dict(zip((r["id"] for r in rooms),selected)),previous)


def room_fcfs(plan):
    plan=validate_rooms(plan)
    remaining={s["id"]:s["capacity"] for s in plan["slots"]}
    result={}
    for r in plan["rooms"]:
        sid=next((s["id"] for s in plan["slots"] if _eligible(r,s) and remaining[s["id"]]>=r["size"]),None)
        result[r["id"]]=sid
        if sid is not None:remaining[sid]-=r["size"]
    return _report(plan,result,{})


def verify_rooms(plan, result, previous=None):
    """Independent capacity, group and time-window checks; no calls to solver."""
    previous=previous or {}
    requests={r["id"]:r for r in plan["rooms"]}
    slots={s["id"]:s for s in plan["slots"]}
    a=result.get("assignments")
    if not isinstance(a,dict) or set(a)!=set(requests):
        raise VerificationError("Room roster must contain one outcome per group.")
    counts=Counter()
    for rid,sid in a.items():
        if sid is None:continue
        if not isinstance(sid,str) or sid not in slots:raise VerificationError("Unknown room slot.")
        r,s=requests[rid],slots[sid]
        if not (r["start"]<=s["start"] and s["end"]<=r["end"] and s["end"]-s["start"]==15):
            raise VerificationError("Room assignment outside common availability.")
        counts[sid]+=r["size"]
    if any(counts[sid]>s["capacity"] for sid,s in slots.items()):
        raise VerificationError("Room assignments exceed simultaneous service positions.")
    if (result.get("residents_allocated")!=sum(counts.values())
        or result.get("residents_total")!=sum(r["size"] for r in requests.values())
        or result.get("rooms_total")!=len(requests)
        or result.get("rooms_allocated")!=sum(sid is not None for sid in a.values())
        or result.get("movements")!=sum(previous.get(rid) is not None and previous[rid]!=sid for rid,sid in a.items())
        or {s["id"]:s["used"] for s in result.get("slots",[])}!={sid:counts[sid] for sid in slots}):
        raise VerificationError("Room allocation totals do not reconcile.")
    return {"passed":True,"checks":["One outcome per whole room","Common 15-minute window","Resident-weighted slot capacity","Allocation and movement totals"]}
