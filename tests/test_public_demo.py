import unittest
from garam_pani.api import MemoryStore, route_request

class DemoSessionTests(unittest.TestCase):
    def test_sessions_are_isolated(self):
        store, key = MemoryStore(), "unit-test-coordinator-key"
        def request(method, path, body=None, auth=""):
            return route_request(method, path, body or {}, {"authorization": auth}, store, key)
        a = "Demo " + request("POST", "/demo-session")[1]["token"]
        b = "Demo " + request("POST", "/demo-session")[1]["token"]
        coordinator = "Bearer " + key
        self.assertEqual(request("GET", "/hostels/boys/demo")[0], 401)
        fixture = request("GET", "/hostels/boys/demo", auth=a)[1]
        self.assertEqual(request("POST", "/hostels/boys/rosters/approve", {"plan": fixture["plan"], "base_version": 0}, a)[0], 200)
        self.assertEqual(request("GET", "/hostels/boys/rosters/current", auth=a)[1]["version"], 1)
        for auth in (b, coordinator):
            self.assertEqual(request("GET", "/hostels/boys/rosters/current", auth=auth)[1]["version"], 0)
        self.assertEqual(request("GET", "/hostels/girls/rosters/current", auth=a)[1]["version"], 0)
        self.assertEqual(request("GET", "/hostels/boys/demo", auth=a+"tampered")[0], 401)

if __name__ == "__main__":
    unittest.main()
