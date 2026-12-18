import copy
import random
import unittest
from api import quote
from pricing import allocate
from returns import refund


def row(i, price, qty=1, **extra):
    return dict(id=i, price=price, qty=qty, **extra)


def oracle(rows,d):
    weights = {r["id"]:r["price"]*r["qty"] for r in rows}
    caps = {r["id"]:min(weights[r["id"]],r.get("cap",weights[r["id"]])) for r in rows}
    d = min(d,sum(caps.values()))
    out = {}
    while weights:
        total = sum(weights.values())
        fixed = [i for i,w in weights.items() if caps[i]*total <= w*d]
        if not fixed:
            out.update((i,w*d//total) for i,w in weights.items())
            remaining = d-sum(out[i] for i in weights)
            for i in sorted(weights,key=lambda j:(-(weights[j]*d%total),j))[:remaining]:
                out[i] += 1
            break
        for i in fixed:
            out[i] = caps[i]
            d -= caps[i]
            del weights[i]
    return out


class Regression(unittest.TestCase):
    def test_compatibility(self):
        self.assertEqual(quote([dict(price=5,qty=2,cap=1),dict(price=4,qty=1)],99),9)
        self.assertRaises(ValueError,quote,[row("a",1),dict(price=2,qty=1)])
        self.assertRaises(ValueError,allocate,[dict(price=2,qty=1)],2)

    def test_ties(self):
        rows = [row("b",1),row("",1),row("a",1),row("z",0)]
        result = allocate(rows,2)
        self.assertEqual(list(result),["b","","a","z"])
        self.assertEqual(result,{"b":0,"":1,"a":1,"z":0})
        self.assertEqual(allocate([row("x",0)],5),{"x":0})

    def test_caps(self):
        rows = [row("b",200,cap=10),row("x",100,cap=35),row("a",70),row("d",30)]
        self.assertEqual(allocate(rows,113),oracle(rows,113))
        self.assertEqual(allocate(rows,1000),oracle(rows,1000))
        self.assertEqual(quote(rows,113),287)

    def test_integer_precision(self):
        n=10**30
        rows=[row("z",n),row("a",n-1)]
        self.assertEqual(allocate(rows,1),{"a":0,"z":1})
        self.assertEqual(refund([row("r",2,n)],n-1,{"r":n-1},{"r":n}),2)

    def test_split_return(self):
        rows=[row("a",5,4),row("b",10,2,cap=0)]
        self.assertEqual(refund(rows,7,{},{"a":2}),6)
        self.assertEqual(refund(rows,7,{"a":2},{"a":4,"b":1}),17)
        self.assertEqual(refund(rows,7,{},{"a":4,"b":2}),quote(rows,7))

    def test_validation(self):
        for r in [row("x",True),row("x",0,False),row("x",1,0),row("x",1,cap=-1),
                  row("x",1,cap=None),row(2,1),{"id":"x","price":4}]:
            self.assertRaises(ValueError,allocate,[r],1)
        rows=[row("x",2,3)]
        self.assertRaises(ValueError,quote,rows*2)
        for d in [True,-1,0.0]:
            self.assertRaises(ValueError,quote,rows,d)

    def test_return_validation(self):
        for a,b in [({"x":1},{}),({},{"a":0}),({"a":0},{}),({},{"x":2}),
                    ({},{"x":True}),({"x":-1},{"x":0}),({},{"x":1.0})]:
            self.assertRaises(ValueError,refund,[row("x",1)],0,a,b)

    def test_random(self):
        rng=random.Random(987)
        for _ in range(120):
            rows=[row(str(i),rng.randrange(50),rng.randrange(1,10),cap=rng.randrange(150))
                  for i in range(rng.randrange(1,18))]
            rng.shuffle(rows)
            old=copy.deepcopy(rows)
            d=rng.randrange(600)
            self.assertEqual(allocate(rows,d),oracle(rows,d))
            self.assertEqual(rows,old)

    def test_scale(self):
        rows=[row(str(i),10**20,10**10,cap=i) for i in range(50000)]
        self.assertEqual(sum(allocate(rows,10**9).values()),10**9)
