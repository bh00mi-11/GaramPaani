import unittest
from copy import deepcopy
from unittest.mock import patch
from garam_pani.demo import hostel_fixture
from garam_pani.engine import solve
from garam_pani.verification import verify, VerificationError
from garam_pani.recommendations import recommend
from garam_pani.api import dispatch, MemoryStore

class VerificationTest(unittest.TestCase):
    def setUp(self):
        self.plan = hostel_fixture("girls")
        self.result = solve(self.plan)

    def test_valid_and_corrupt_assignments(self):
        self.assertTrue(verify(self.plan, self.result)["passed"])
        for mutation in ("overbook", "missing", "outside", "unknown", "false_count", "false_move"):
            with self.subTest(mutation=mutation):
                result=deepcopy(self.result)
                a=result["assignments"]
                if mutation=="overbook": a["E5"]="S1"
                if mutation=="missing": del a["E1"]
                if mutation=="outside": a["E1"]="S3"
                if mutation=="unknown": a["E1"]="fake"
                if mutation=="false_count": result["served"]+=1
                if mutation=="false_move": result["movements"]+=1
                with self.assertRaises(VerificationError):
                    verify(self.plan,result)

    def test_closed_slot_and_locked_booking(self):
        p=deepcopy(self.plan)
        p["slots"][0]["closed"]=True
        with self.assertRaises(VerificationError): verify(p,self.result)
        p=deepcopy(self.plan)
        req=next(r for r in p["requests"] if r["id"]=="F1")
        req.update(locked=True,previous="S1")
        with self.assertRaises(VerificationError): verify(p,self.result)

    def test_invalid_solver_cannot_publish(self):
        store=MemoryStore()
        corrupt=deepcopy(self.result)
        corrupt["assignments"]["E5"]="S1"
        with patch("garam_pani.api.solve", return_value=corrupt):
            status, payload=dispatch("POST","/hostels/girls/rosters/approve",
                {"base_version":0,"plan":self.plan},{},store)
        self.assertEqual(status,422)
        self.assertIn("blocked",payload["error"])
        self.assertEqual(store.read("girls")["version"],0)

    def test_recommendations_measured_and_non_mutating(self):
        before=deepcopy(self.plan)
        r=recommend(self.plan,self.result,"E5")
        self.assertEqual(self.plan,before)
        a,b=r["options"]
        self.assertEqual((a["kind"],a["slot_id"],a["gain"],a["movements"]),("capacity","S1",1,0))
        self.assertEqual((b["kind"],b["student_id"],b["slot_id"],b["gain"],b["movements"]),("availability","E5","S2",1,0))
        full=hostel_fixture("boys")
        self.assertEqual(recommend(full,solve(full),"F1")["status"],"all_allocated")

    def test_recovery_verification_rejects_missing_consent(self):
        store=MemoryStore()
        def post(path,b):return dispatch("POST","/hostels/girls/rosters/"+path,b,{},store)
        base=post("approve",{"base_version":0,"plan":self.plan})[1]
        rid=next(k for k,v in base["result"]["assignments"].items() if v=="S1")
        args={"base_version":1,"student_id":rid,"reason":"no_show","clock":355}
        proposal=post("release-preview",args)[1]
        status, published=post("release-confirm",{**args,"confirmed":True,"accepted_offers":proposal["offers"]})
        self.assertEqual(status,200)
        self.assertEqual(published["verification"]["scope"],"recovery")
        self.assertEqual(len(published["verification"]["checks"]),7)
        with self.assertRaises(VerificationError):
            verify(published["plan"],published["result"],previous=base["result"]["assignments"],released=rid,accepted=[],clock=355)
        with self.assertRaises(VerificationError):
            verify(published["plan"],published["result"],previous=base["result"]["assignments"],released=rid,accepted=proposal["offers"],clock=360)

if __name__=="__main__":unittest.main()
