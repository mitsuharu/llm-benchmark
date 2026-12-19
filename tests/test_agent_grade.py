import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from scripts import agent_grade
from scripts.agent_runner import load_manifest
from maintenance_examples import GOOD

IMAGE = "sha256:" + "0"*64


def fixture(root, all_cases=False, repeat=3, status="completed", orchestrator="single"):
    manifest = load_manifest()
    cases = manifest["cases"] if all_cases else manifest["cases"][:1]
    data = {k:manifest[k] for k in ("benchmark_family","suite_version","source_benchmark_commit","source_benchmark_version")}
    data.update(schema_version=1, run_id="fixture", official=False, orchestrator=orchestrator,
                profile="pilot", budget=manifest["profiles"]["pilot"],
                docker_image=None, cases=[])
    answers = {}
    for c in cases:
        case = c["id"]
        rows = [dict(number=i, status=status, selected_candidate="candidate-1") for i in range(1,repeat+1)]
        data["cases"].append(dict(case_id=case,max_score=c["max_score"],repeat=repeat,repetitions=rows))
        answers[case] = {}
        for i in range(1,repeat+1):
            if status == "running":
                continue
            answer = json.dumps(GOOD[case])
            answers[case][str(i)] = answer
            (root / f"{case}-{i}.json").write_text(answer)
    (root/"result.json").write_text(json.dumps(data))
    (root/"answers.json").write_text(json.dumps(answers))
    return data


class GradingTests(unittest.TestCase):
    def test_pinned_source(self):
        spec = agent_grade.verify_grader(load_manifest())
        self.assertEqual(spec["grader_version"],"0.1.0")

    def test_full_score_and_original_unchanged(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            fixture(root, all_cases=True)
            source = (root/"result.json").read_bytes()
            weights = {c["id"]:c["max_score"] for c in load_manifest()["cases"]}
            grader = Mock(side_effect=lambda k,a,i: {"score":weights[k]})
            report = agent_grade.evaluate(root, IMAGE, grader)
            self.assertEqual(report["total"],100)
            self.assertFalse(report["official"])
            self.assertEqual(report["review_status"],"required")
            self.assertEqual(grader.call_count,12)
            self.assertEqual(source,(root/"result.json").read_bytes())

    def test_partial_and_unavailable_do_not_produce_total(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            fixture(root, status="running")
            grader = Mock()
            report = agent_grade.evaluate(root, IMAGE, grader)
            self.assertIsNone(report["total"])
            self.assertIsNone(report["cases"][0]["score"])
            grader.assert_not_called()
            fixture(root, status="api_error")
            report = agent_grade.evaluate(root, IMAGE, grader)
            self.assertIsNone(report["cases"][0]["score"])
            grader.assert_not_called()

    def test_checkpoint_mismatch_rejected_before_execution(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            fixture(root)
            (root/"maint-01-1.json").write_text("{}")
            grader = Mock()
            with self.assertRaises(ValueError):
                agent_grade.evaluate(root,IMAGE,grader)
            grader.assert_not_called()

    def test_mutation_during_grade_rejected(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            fixture(root)
            def mutating_grader(*args):
                (root/"answers.json").write_text("{}")
                return {"score":1}
            with self.assertRaises(ValueError):
                agent_grade.evaluate(root,IMAGE,mutating_grader)

    def test_unselected_candidate_is_zero(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = fixture(root, status="no_candidate", orchestrator="independent")
            for row in data["cases"][0]["repetitions"]:
                row["selected_candidate"] = None
            (root/"result.json").write_text(json.dumps(data))
            grader = Mock()
            report = agent_grade.evaluate(root,IMAGE,grader)
            self.assertEqual(report["cases"][0]["score"],0)
            grader.assert_not_called()

    def test_role_mapping_validation(self):
        from scripts.agent_core.model_config import public_configuration
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = fixture(root, repeat=1)
            data.update(public_configuration({"base_url":"http://example/v1","model":"fixture"}, "single"))
            row = data["cases"][0]["repetitions"][0]
            row["events"] = [{"role":"single","model_key":"default"}]
            row["phases"] = [{"role":"single","model_key":"default"}]
            (root/"result.json").write_text(json.dumps(data))
            grader = Mock(return_value={"score":1})
            agent_grade.evaluate(root, IMAGE, grader)
            grader.reset_mock()
            row["events"][0]["model_key"] = "incorrect"
            (root/"result.json").write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "role model mismatch"):
                agent_grade.evaluate(root, IMAGE, grader)
            grader.assert_not_called()
