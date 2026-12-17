"""Check trusted contracts and compare their evaluations to Python fixtures."""
import json
import os
import re
import subprocess
import unittest

from scripts import grade_v020 as grade
from scripts import lean_grade as verifier
from scripts import lean_suite as suite

if __package__:
    from .lean_examples import PROOFS
    from .maintenance_examples import GOOD
else:
    from lean_examples import PROOFS
    from maintenance_examples import GOOD


class LeanTests(unittest.TestCase):
    def test_inventory(self):
        self.assertEqual(len(suite.CASES), 8)
        self.assertEqual(sum(c["max_score"] for c in suite.CASES.values()), 100)
        self.assertTrue(set(suite.CASES).isdisjoint(grade.CASES))
        for key in suite.CASES:
            prompt = suite.prompt(key)
            self.assertEqual(prompt.count("  -- PROOF"), 2)
            self.assertNotIn("#print axioms", prompt)

    def test_reject(self):
        for text in ("{}", "[]", '{"First.lean":"a","First.lean":"b","Second.lean":"c"}'):
            self.assertFalse(grade.grade("lean-01", text)["format_ok"])
        for body in ("sorry","admit","exact sorryAx _ true","run_tac foo","trivial\naxiom bad : False",
                     "exact by native_decide", "set_option maxHeartbeats 0 in simp", "-- fake"):
            self.assertEqual(verifier.check("lean-01","First.lean",body,None)["status"],"forbidden")
        for log in ("", "'x' depends on axioms: [sorryAx]", "'x' depends on axioms: [bad]",
                    "'other' does not depend on any axioms"):
            self.assertFalse(verifier.audited("x",log))


def image(tag):
    return subprocess.check_output(["docker","image","inspect","--format","{{.Id}}",tag],text=True).strip()


# These scripts execute only the repository's handwritten fixtures, never a model submission.
PROBES = [
    ("""import asyncio
from cache import Cache
async def probe():
    c = Cache()
    ready, resume = asyncio.Event(), asyncio.Event()
    async def slow(*args):
        ready.set()
        await resume.wait()
        return 1
    async def fast(*args):
        return 2
    old = asyncio.create_task(c.get('a','x',slow))
    await ready.wait()
    c.invalidate('a','x')
    await c.get('a','x',fast)
    resume.set()
    await old
    return [await c.get('a','x',slow)]
answer = asyncio.run(probe())""",
     "[(publish (publish (invalidate ⟨0,none⟩) 1 2) 0 1).value.getD 0]"),
    ("""from returns import refund
answer = [refund([dict(id='a',price=7,qty=5)],d,{'a':a},{'a':b})
          for d in [0,3,12,35] for a in range(6) for b in range(a,6)]""",
     "[" + ",".join(f"refund 7 {d//5} {d%5} {a} {b}" for d in [0,3,12,35]
                    for a in range(6) for b in range(a,6)) + "]"),
    ("""from history import Document
s = Document('1')
s.commit(0,[(0,1,'2')])
s.undo()
answer = [int(s.text),s.revision,len(s.past),len(s.future)]""",
     "let s := undo (commit ⟨1,0,[],[]⟩ 2); [s.body,s.rev,s.past.length,s.future.length]"),
    ("""from api import duration
from rules import advance
answer = [duration([[0,8,1],[2,0,7],[5,1,0]])] + [advance(t,3,(8,20),False) for t in range(9)]""",
     "[(best [22,6]).getD 0] ++ (List.range 9).map (fun t => service t 3 8)")
]


@unittest.skipUnless(os.getenv("LEAN_TEST") == "1", "requires Docker and Lean")
class LeanDockerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.image = image(suite.IMAGE)

    def test_reference(self):
        for key, pair in zip(suite.CASES, PROOFS, strict=True):
            with self.subTest(key=key):
                case = suite.CASES[key]
                answer = dict(zip(case["files"], pair, strict=True))
                row = grade.grade(key,json.dumps(answer),self.image)
                self.assertEqual(row["score"],case["max_score"],row)

    def test_partial(self):
        answer = {"First.lean":"omega","Second.lean":"rfl"}
        row = grade.grade("lean-02",json.dumps(answer),self.image)
        self.assertEqual(row["score"],5,row)
        self.assertEqual(row["tests"][1]["status"],"error")

    def test_contracts(self):
        src = (suite.ROOT/"lean/Contracts.lean").read_text("utf8")
        names = re.findall(r"^theorem (\w+)",src,re.M)
        self.assertGreaterEqual(len(names),10)
        src += "".join(f"\n#print axioms {name}\n" for name in names)
        for _,expr in PROBES:
            src += f"\n#eval IO.println (toString ({expr} : List Nat))\n"
        code, log = verifier.run(self.image,"",src)
        self.assertEqual(code,0,log)
        for name in names:
            self.assertTrue(verifier.audited(name,log),log)
        values = [json.loads(line) for line in log.splitlines() if line.startswith("[")]
        self.assertEqual(len(values),len(PROBES))
        python_image = image(grade.IMAGE)
        for i, ((probe,_), expected) in enumerate(zip(PROBES,values),1):
            key = f"maint-{i:02}"
            driver = """import sys,json,pathlib
files,_ = json.load(sys.stdin)
for name,src in files.items():
    pathlib.Path(name).write_text(src,encoding='utf8')
sys.path.insert(0,'/tmp')
""" + probe + "\nprint(json.dumps(answer))"
            status, actual = grade.run_check(GOOD[key],None,python_image,driver=driver)
            self.assertEqual((status,actual),("ok",expected),key)
