import itertools
import random
import unittest
from unittest.mock import patch
from garam_pani.api import MemoryStore, route_request
from garam_pani.engine import InputError
from garam_pani.rooms import fixture, solve_rooms, room_fcfs, verify_rooms, validate_rooms
from garam_pani.verification import VerificationError


class RoomTests(unittest.TestCase):
    def test_demo_comparison(self):
        for hostel, total in [('boys', 11), ('girls', 13)]:
            plan = fixture(hostel)
            result = solve_rooms(plan)
            self.assertEqual((result['residents_allocated'], result['residents_total']), (11, total))
            self.assertEqual(room_fcfs(plan)['residents_allocated'], 7)
            self.assertTrue(verify_rooms(plan, result)['passed'])
            self.assertEqual(solve_rooms(plan), result)

    def test_exhaustive_oracle(self):
        rng = random.Random(42)
        for _ in range(50):
            slots = [{'id': str(i), 'start': 360+15*i, 'end': 375+15*i,
                      'capacity': rng.randrange(5)} for i in range(3)]
            rooms = []
            for i in range(5):
                a = rng.randrange(3)
                b = rng.randrange(a+1, 4)
                rooms.append({'id': str(i), 'size': rng.randrange(1, 5),
                              'start': 360+15*a, 'end': 360+15*b})
            previous = {r['id']: rng.choice([None, '0', '1', '2']) for r in rooms}
            plan = {'rooms': rooms, 'slots': slots}
            optimum = (-1, -100, -1)
            for choice in itertools.product([None, 0, 1, 2], repeat=len(rooms)):
                usage = [0]*3
                score = [0, 0, 0]
                for r, j in zip(rooms, choice):
                    if j is not None:
                        s = slots[j]
                        if not r['start'] <= s['start'] < s['end'] <= r['end']:
                            break
                        usage[j] += r['size']
                        score[0] += r['size']
                        score[2] += 1
                    score[1] -= int(previous[r['id']] is not None and previous[r['id']] != (None if j is None else str(j)))
                else:
                    if all(u <= s['capacity'] for u, s in zip(usage, slots)):
                        optimum = max(optimum, tuple(score))
            result = solve_rooms(plan, previous)
            self.assertEqual((result['residents_allocated'], -result['movements'], result['rooms_allocated']), optimum)
            self.assertTrue(verify_rooms(plan, result, previous)['passed'])

    def test_no_split_and_window(self):
        plan = {'rooms': [{'id':'R','size':3,'start':360,'end':390}], 'slots': fixture('boys')['slots'][:2]}
        for s in plan['slots']: s['capacity'] = 2
        result = solve_rooms(plan)
        self.assertIsNone(result['assignments']['R'])
        self.assertEqual(result['waitlist'][0]['reason'], 'whole_room_capacity')
        plan['rooms'][0].update(start=361, end=374)
        self.assertEqual(solve_rooms(plan)['waitlist'][0]['reason'], 'no_common_slot')

    def test_bad_input_and_verifier(self):
        plan = fixture('boys')
        plan['rooms'][0]['size'] = True
        with self.assertRaises(InputError): validate_rooms(plan)
        plan = fixture('boys')
        plan['rooms'].append(plan['rooms'][0])
        with self.assertRaises(InputError): validate_rooms(plan)
        plan = fixture('boys')
        result = solve_rooms(plan)
        result['assignments']['R101'] = 'S1'
        with self.assertRaises(VerificationError): verify_rooms(plan, result)
        with patch('garam_pani.rooms.MAX_STATES', 1):
            with self.assertRaises(InputError): solve_rooms(plan)

    def test_api_isolation_and_versions(self):
        store, secret = MemoryStore(), 'test-key'
        def call(method, path, body=None, token=''):
            return route_request(method, path, body or {}, {'authorization': token}, store, secret)
        a = 'Demo ' + call('POST', '/demo-session')[1]['token']
        b = 'Demo ' + call('POST', '/demo-session')[1]['token']
        root = '/hostels/boys'
        self.assertEqual(call('GET', root+'/rooms/demo')[0], 401)
        plan = call('GET', root+'/rooms/demo', token=a)[1]['plan']
        body = {'plan': plan, 'base_version': 0}
        self.assertEqual(call('POST', root+'/rooms/preview', body, a)[0], 200)
        self.assertEqual(call('GET', root+'/rooms/demo', token=a)[1]['current']['version'], 0)
        with patch('garam_pani.api.solve_rooms', return_value={'assignments': {}}):
            self.assertEqual(call('POST', root+'/rooms/save', body, a)[0], 422)
        self.assertEqual(call('POST', root+'/rooms/save', body, a)[0], 200)
        self.assertEqual(call('POST', root+'/rooms/save', body, a)[0], 409)
        self.assertEqual(call('GET', root+'/rooms/demo', token=a)[1]['current']['version'], 1)
        self.assertEqual(call('GET', root+'/rooms/demo', token=b)[1]['current']['version'], 0)
        self.assertEqual(call('GET', '/hostels/girls/rooms/demo', token=a)[1]['current']['version'], 0)
        self.assertEqual(call('GET', root+'/rosters/current', token=a)[1]['version'], 0)
        body['base_version'] = 1
        body['plan']['rooms'].pop(0)
        self.assertEqual(call('POST', root+'/rooms/save', body, a)[0], 400)
