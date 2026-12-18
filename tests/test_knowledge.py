import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts import grade_knowledge as g
from scripts.knowledge import CASES, prompt


class KnowledgeTests(unittest.TestCase):
    def test_questions(self):
        self.assertEqual(len(CASES), 30)
        self.assertEqual(sum(c["max_score"] for c in CASES.values()),100)
        for k in CASES:
            self.assertNotIn(g.FACTS[k]["evidence"],prompt(k))
            self.assertNotIn("oldid=",prompt(k))

    def test_aliases(self):
        self.assertTrue(g.automatic("knowledge-06","回答｜静岡｜山梨"))
        self.assertTrue(g.automatic("knowledge-17","回答|１２８|16"))
        self.assertIsNone(g.automatic("knowledge-17","回答|16|128"))
        self.assertIsNone(g.automatic("knowledge-08","回答｜1964｜大阪駅"))
        self.assertIsNone(g.automatic("knowledge-21","誤前提｜架空の日時を追記"))
        self.assertIsNone(g.automatic("knowledge-01","回答｜ルネサンス｜最後の晩餐｜extra"))

    def test_review_and_missing(self):
        with TemporaryDirectory() as tmp:
            d = Path(tmp)
            def write(name,obj):
                (d/name).write_text(json.dumps(obj),"utf8")
            write("result.json",dict(model="fixture",benchmark_commit="fixture",
                  benchmark_version="0.2.0",cases=[dict(case_id=k) for k in CASES]))
            for k in CASES:
                f = g.FACTS[k]
                text = "回答｜"+"｜".join(a[0] for a in f["aliases"]) if f["aliases"] else f["kind"]+"｜根拠"
                write(k+"-repeats.json",[dict(status="completed")]*3)
                for n in range(1,4):
                    (d/f"{k}-{n}.md").write_text(text,"utf8")
            q = {}
            self.assertIsNone(g.grade(d,{},q)["knowledge_score"])
            self.assertEqual(len(q),10)
            for v in q.values():
                v.update(label=g.FACTS[v["case_id"]]["kind"],verdicts=["supported"]*2,
                         fabricated=False,reason="test")
            self.assertEqual(g.grade(d,q,{})["knowledge_score"],100)
            v = next(iter(q.values()))
            v["answer"] += "!"
            with self.assertRaises(ValueError):
                g.grade(d,q,{})
            v["answer"] = v["answer"][:-1]
            v["fabricated"] = True
            result = g.grade(d,q,{})
            self.assertEqual(result["metrics"]["fabrication"]["numerator"],3)
            self.assertEqual(result["knowledge_score"],96)
            write("knowledge-01-repeats.json",[dict(status="timeout")]*3)
            self.assertIsNone(g.grade(d,q,{})["knowledge_score"])

    def test_abstention(self):
        t = dict(g.automatic("knowledge-01","不明"),kind="回答")
        metrics = g.metrics([t])
        self.assertIsNone(metrics["precision"]["rate"])
        self.assertEqual(metrics["over_refusal"]["rate"],1)
