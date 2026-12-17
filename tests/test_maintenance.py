import io
import json
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import os
import subprocess
import unittest

from scripts import grade_v020 as grade
from scripts import maintenance as suite
from scripts.maintenance_grade import checks, evaluate
if __package__:
    from .maintenance_examples import GOOD
else:
    from maintenance_examples import GOOD


class MaintenanceTests(unittest.TestCase):
    def test_inventory(self):
        self.assertEqual(set(GOOD),set(suite.CASES))
        self.assertTrue(set(suite.CASES).isdisjoint(grade.CASES))
        self.assertEqual(sum(c["max_score"] for c in suite.CASES.values()),100)
        for name,case in suite.CASES.items():
            text = suite.prompt(name)
            self.assertIn("test_legacy.py",text)
            self.assertNotIn("test_regression",text)
            self.assertEqual(set(case["files"]),set(GOOD[name]))
            self.assertEqual(len(set(checks(name))),11)
            bad = dict(GOOD[name], **{"test_legacy.py":""})
            self.assertFalse(grade.grade(name,json.dumps(bad))["format_ok"])

    def test_total_requires_every_case_and_repeat(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            cases = [{"case_id": key} for key in suite.CASES]
            rows = [{"status": "completed"} for _ in range(3)]
            for key in suite.CASES:
                (folder / f"{key}-repeats.json").write_text(json.dumps(rows))
                for i in range(1,4):
                    (folder / f"{key}-{i}.md").write_text("{}")

            def report(selected):
                data = dict(benchmark_version="0.2.0", benchmark_commit="fixture", cases=selected)
                (folder / "result.json").write_text(json.dumps(data))
                buf = io.StringIO()
                def mock_grade(key, answer, image):
                    return {"score": suite.CASES[key]["max_score"]}
                with patch("sys.argv", ["grade",tmp,"--docker"]), redirect_stdout(buf), \
                     patch.object(subprocess,"check_output",return_value="image"), \
                     patch.object(grade,"grade",side_effect=mock_grade):
                    grade.main()
                return json.loads(buf.getvalue())["maintenance_score"]

            self.assertEqual(report(cases),100)
            self.assertIsNone(report(cases[:-1]))
            rows[1]["status"] = "timeout"
            (folder / "maint-04-repeats.json").write_text(json.dumps(rows))
            self.assertIsNone(report(cases))

    def test_preservation_gate(self):
        def fail_legacy(files, test, image, driver):
            return "ok", not (test and test.startswith("test_legacy"))
        result = evaluate("maint-02",json.dumps(GOOD["maint-02"]),"fake",fail_legacy,grade.unique)
        self.assertFalse(result["legacy_passed"])
        self.assertEqual(result["score"],0)

    @unittest.skipUnless(os.getenv("V020_DOCKER_TEST")=="1","requires Docker")
    def test_reference_and_original(self):
        image = subprocess.check_output(
            ["docker","image","inspect","--format","{{.Id}}",grade.IMAGE],text=True).strip()
        for key,c in suite.CASES.items():
            with self.subTest(case=key):
                result = grade.grade(key,json.dumps(GOOD[key]),image)
                self.assertEqual(result["score"],c["max_score"],result)
                folder = suite.ROOT/c["folder"]
                original = {f:(folder/f).read_text("utf8") for f in c["files"]}
                baseline = grade.grade(key,json.dumps(original),image)
                self.assertTrue(baseline["legacy_passed"],baseline)
                self.assertLess(baseline["score"],c["max_score"],baseline)
