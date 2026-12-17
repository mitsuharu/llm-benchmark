"""Only fixed, reviewed fixtures are run in CI. Never read model submissions here."""
import json
import os
import subprocess
import unittest
from unittest.mock import patch

from scripts import grade_v020 as g


class Grading(unittest.TestCase):
    def test_manifest(self):
        old = json.loads((g.ROOT / "benchmarks/v0.1.0/manifest.json").read_text("utf8"))
        self.assertEqual(len(g.CASES), 22)
        for c in old["cases"]:
            new = g.CASES[c["id"]]
            self.assertEqual(new["weight"] * 2, c["weight"])
            self.assertEqual((g.SUITE / new["prompt"]).read_bytes(),
                             (g.ROOT / "benchmarks/v0.1.0" / c["prompt"]).read_bytes())
        self.assertEqual({k for k,c in g.CASES.items() if c.get("grading") == "python"}, set(g.CHECKS))
        self.assertEqual({k for k,c in g.CASES.items() if c.get("grading") == "json"}, set(g.EXPECTED))

    def test_strict_json(self):
        for k, expected in g.EXPECTED.items():
            self.assertEqual(g.grade(k, json.dumps(expected))["score"], g.CASES[k]["weight"])
        for text in ['{"finish":9.0,"starts":[0,0,4,3,6,7]}',
                     '{"finish":9,"finish":9,"starts":[0,0,4,3,6,7]}',
                     '{"finish":9,"starts":[false,0,4,3,6,7]}', '~~~', 'NaN']:
            self.assertEqual(g.grade("logic-01", text)["score"], 0)

    def test_paths(self):
        for obj in [{"../service.py":""}, {"service.py":""}, {"service.py":2,"cache.py":""}]:
            self.assertFalse(g.grade("patch-01", json.dumps(obj))["format_ok"])

    def test_partial(self):
        with patch.object(g, "run_check", side_effect=[("ok",True),("ok",[])] + [("timeout",None)]*4):
            self.assertAlmostEqual(g.grade("algo-01",'{"solution.py":""}',"fixture")["score"], 0.8)

    @unittest.skipUnless(os.getenv("V020_DOCKER_TEST") == "1", "requires local Docker image")
    def test_containers(self):
        image = subprocess.check_output(["docker","image","inspect","--format","{{.Id}}",g.IMAGE],text=True).strip()
        bad = g.grade("algo-01", '{"solution.py":"def :"}', image)
        self.assertFalse(bad["compiled"])
        src = """def merge(intervals):
    result = []
    for a,b in sorted(intervals):
        if b <= a:
            continue
        if result and a < result[-1][1]:
            result[-1][1] = max(result[-1][1],b)
        else:
            result.append([a,b])
    return result
"""
        good = g.grade("algo-01", json.dumps({"solution.py":src}), image)
        self.assertEqual(good["score"], 4, good)
        files = {"cache.py":"def key(u,q): return (u,q.strip().casefold())",
                 "service.py":"""import cache
def search(store,user,q,fetch):
    k = cache.key(user,q)
    if k not in store:
        store[k] = list(fetch(user,q))
    return list(store[k])
"""}
        result = g.grade("patch-01", json.dumps(files), image)
        self.assertEqual(result["score"], 7, result)

        shortest = """from collections import deque
def shortest(nums,k):
    q = deque([(0,0)])
    total, best = 0, len(nums)+1
    for i,n in enumerate(nums,1):
        total += n
        while q and total-q[0][1] >= k:
            best = min(best, i-q.popleft()[0])
        while q and q[-1][1] >= total:
            q.pop()
        q.append((i,total))
    return best if best <= len(nums) else -1
"""
        state = """def reduce_events(events):
    s = [0,False,None,None]
    for kind,n,value in events:
        if kind == 'start' and n > s[0]:
            s = [n,bool(value.strip()),None,None]
        elif n == s[0] and s[1] and kind in ('ok','error','cancel'):
            s = [n,False,value if kind=='ok' else None,value if kind=='error' else None]
    return s
"""
        for k,src in (("algo-02",shortest),("state-01",state)):
            result = g.grade(k, json.dumps({"solution.py":src}), image)
            self.assertEqual(result["score"], g.CASES[k]["weight"], result)
