import itertools
import random
import unittest
from copy import deepcopy
from garam_pani.demo import fixture
from garam_pani.engine import solve, fcfs, capacity_advisor, alternatives, with_previous, InputError, _terms
from garam_pani.api import dispatch, MemoryStore


class EngineTests(unittest.TestCase):
    def test_demo(self):
        p = fixture()
        a = solve(p)
        self.assertEqual(fcfs(p)["served"], 6)
        self.assertEqual(a["served"], 9)
        self.assertEqual(a["bottlenecks"][0]["deficit"], 2)
        self.assertEqual(a["bottlenecks"][0]["demand"], 6)
        self.assertEqual(a["bottlenecks"][0]["capacity"], 4)
        self.assertEqual([x["gain"] for x in capacity_advisor(p)["options"]], [1, 0, 0])
        self.assertEqual(capacity_advisor(p, increment=2)["options"][0]["served"], 11)
        option = alternatives(p, a["bottlenecks"][0]["waitlisted"][0])[0]
        self.assertEqual((option["slot_id"], option["gain"], option["extension_minutes"]), ("S2", 1, 15))

    def test_repair(self):
        p = fixture()
        initial = solve(p)
        revised = with_previous(p, initial["assignments"])
        rid = next(r["id"] for r in revised["requests"] if r["id"].startswith("E") and initial["assignments"][r["id"]])
        r = next(r for r in revised["requests"] if r["id"] == rid)
        r.update(start=390, end=405)
        result = solve(revised)
        self.assertEqual(result["served"], 10)
        self.assertEqual(result["movements"], 1)
        self.assertEqual(result["assignments"][rid], "S3")

    def test_fairness_and_lock(self):
        p = fixture()
        p["slots"] = p["slots"][:1]
        p["requests"] = [{"id": "a", "start": 360, "end": 375, "history": 0},
                         {"id": "b", "start": 360, "end": 375, "history": 7}]
        p["slots"][0]["capacity"] = 1
        self.assertEqual(solve(p)["assignments"], {"a": None, "b": "S1"})
        p["requests"][0]["previous"] = "S1"
        p["requests"][0]["locked"] = True
        self.assertEqual(solve(p)["assignments"]["a"], "S1")
        p["slots"][0]["capacity"] = 0
        with self.assertRaises(InputError):
            solve(p)

    def test_empty_and_invalid(self):
        self.assertEqual(solve({"slots": [], "requests": []})["served"], 0)
        p = fixture()
        p["slots"] = []
        self.assertEqual(solve(p)["waitlisted"], 11)
        p = fixture()
        p["slots"][0]["capacity"] = -1
        with self.assertRaises(InputError):
            solve(p)

    def test_exhaustive_oracle(self):
        rng = random.Random(2026)
        for _ in range(150):
            p = fixture()
            for s in p["slots"]:
                s["capacity"] = rng.randrange(3)
            p["requests"] = []
            for i in range(rng.randrange(1, 7)):
                left = rng.randrange(3)
                right = rng.randrange(left+1, 4)
                p["requests"].append({"id": str(i), "start": 360+15*left,
                    "end": 360+15*right, "history": rng.randrange(8),
                    "preferred": rng.choice([None,"S1","S2","S3"]),
                    "previous": rng.choice([None,"S1","S2","S3"])})
            slots = p["slots"]
            rank = {s["id"]: i for i,s in enumerate(slots)}
            req = p["requests"]
            choices = [[None]+[s["id"] for s in slots if r["start"]<=s["start"] and s["end"]<=r["end"]] for r in req]
            best = None
            for allocation in itertools.product(*choices):
                if any(allocation.count(s["id"]) > s["capacity"] for s in slots):
                    continue
                terms = tuple(sum(_terms(r, sid, rank)[j] for r,sid in zip(req, allocation)) for j in range(5))
                best = terms if best is None else min(best, terms)
            solution = solve(p)
            self.assertEqual(tuple(solution["objective"].values()), best)
            self.assertEqual(sum(g["deficit"] for g in solution["bottlenecks"]), solution["waitlisted"])


class ApiTests(unittest.TestCase):
    def test_approval_and_stale(self):
        store = MemoryStore()
        body = {"plan": fixture(), "base_version": 0}
        self.assertEqual(dispatch("POST", "/rosters/generate", body, {}, store)[0], 200)
        self.assertEqual(store.read()["version"], 0)
        status, payload = dispatch("POST", "/rosters/approve", body, {}, store)
        self.assertEqual(status, 200)
        self.assertEqual(payload["version"], 1)
        self.assertEqual(dispatch("POST", "/rosters/approve", body, {}, store)[0], 409)
        self.assertEqual(dispatch("GET", "/demo", {}, {}, store, token="secret")[0], 401)
        self.assertEqual(dispatch("GET", "/demo", {}, {"authorization": "Bearer secret"}, store, token="secret")[0], 200)


if __name__ == "__main__":
    unittest.main()
