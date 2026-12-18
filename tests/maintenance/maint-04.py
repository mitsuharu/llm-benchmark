import math
import random
import unittest
from copy import deepcopy
from itertools import permutations, combinations

import api
import planner
import rules
import wire


def matrix(n, d):
    return [[0 if i == j else d for j in range(n+1)] for i in range(n+1)]


def oracle(c, w, k):
    n = len(c)-1
    valid = []
    for route in permutations(range(1, n+1)):
        for fast in combinations(range(1, n+2), k):
            if k == 2 and fast[1] == fast[0]+1:
                continue
            t = 0
            for pos, (a, b) in enumerate(zip((0,)+route, route+(0,)), 1):
                d = c[a][b]
                if d is None or (pos in fast and d < 4):
                    break
                t += 1 if pos in fast else d
                if b:
                    if t > w[b][1]:
                        break
                    t = max(t, w[b][0])+1
            else:
                valid.append((t, route, fast))
    if valid:
        t, route, fast = min(valid)
        return t, sum(v[0] == t for v in valid), route, fast


class Regression(unittest.TestCase):
    def test_rules(self):
        f = rules.advance
        self.assertEqual(f(2, 4, (6, 6), False), 7)
        self.assertEqual(f(1, 4, (6, 6), True), 7)
        self.assertIsNone(f(3, 4, (6, 6), False))
        self.assertIsNone(f(0, 3, None, True))
        self.assertIsNone(f(0, None, None, False))

    def test_duration(self):
        self.assertEqual(api.duration([[0,8,1],[2,0,7],[5,1,0]]), 6)

    def test_infeasible(self):
        c = [[0,4],[None,0]]
        self.assertIsNone(api.duration(c))
        self.assertIsNone(api.plan(c, [None,(0,20)]))
        self.assertIsNone(wire.encode(None))

        # Only the first two consecutive legs can be shortened.
        c = [[0,5,None],[None,0,5],[2,None,0]]
        self.assertIsNone(planner.solve(c, [None,(0,20),(0,20)], 2))

    def test_return(self):
        self.assertEqual(api.plan(matrix(2, 4), [None,(0,1),(0,8)], 2),
                         dict(finish=8, count=1, route=[1,2], fast=[1,3]))

    def test_priority(self):
        c = [[0,1,4],[1,0,4],[1,1,0]]
        self.assertEqual(planner.solve(c, [None,(0,9),(0,9)], 1), (5,2,(1,2),(2,)))

    def test_wait(self):
        c = matrix(4, 1)
        c[0][1] = 3
        self.assertEqual(planner.solve(c, [None]+[(0,15)]*3+[(20,20)], 0),
                         (22,6,(1,2,3,4),()))

    def test_oracle(self):
        rng = random.Random(701)
        for _ in range(12):
            c = [[0 if i == j else rng.choice([None,*range(1,9)]) for i in range(6)] for j in range(6)]
            w = [None]+[(rng.randrange(15), rng.randrange(15,35)) for _ in range(5)]
            before = deepcopy((c,w))
            for k in range(3):
                self.assertEqual(planner.solve(c,w,k), oracle(c,w,k))
                self.assertEqual((c,w), before)

    def test_dense(self):
        c = [[0 if i == j else 4+((i*17+j*31+i*j)%5) for j in range(13)] for i in range(13)]
        # 12 must be last. Every prefix fits, and the fastest return uses permit 2.
        # Permit 1 may be on any of legs 1..11, independently of the 11! orders.
        w = [None]+[(0,100)]*11+[(110,110)]
        self.assertEqual(planner.solve(c,w,2), (112,math.factorial(11)*11,tuple(range(1,13)),(1,13)))

    def test_dense_two_zones(self):
        # Time 25 requires all 13 legs to take one minute. The six remote
        # stops must form one block, inserted in one of seven gaps.
        def road(i, j):
            if i == j:
                return 0
            if (i <= 6) == (j <= 6):
                return 1
            return 4 + (i*31+j*17+i*j) % 5

        c = [[road(i,j) for j in range(13)] for i in range(13)]
        w = [None]+[(0,120)]*12
        self.assertEqual(planner.solve(c,w,2),
                         (25,7*math.factorial(6)**2,tuple(range(1,13)),(7,13)))
