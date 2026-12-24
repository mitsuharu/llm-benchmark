import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts import runner


class VersionTests(unittest.TestCase):
    def test_default_and_explicit_legacy(self):
        root = runner.ROOT
        default = (root / "VERSION").read_text("utf8").strip()
        with TemporaryDirectory() as tmp:
            target = Path(tmp)
            shutil.copyfile(root / "VERSION", target / "VERSION")
            shutil.copytree(root / "benchmarks", target / "benchmarks")
            shutil.copytree(root / "site", target / "site")
            (target / "scripts").mkdir()
            script = target / "scripts/build_site.py"
            shutil.copyfile(root / "scripts/build_site.py", script)
            results = target / "results/v0.2.0"
            results.mkdir(parents=True)
            (results.parent / "model-types.json").write_text(json.dumps({"example": "オープンウェイト"}))
            run = results / "2026-12-17-example"
            lean = results / "lean/2026-12-18-example"
            knowledge = results / "knowledge/2026-12-18-example"
            for folder, ids in [(knowledge, ["knowledge-01", "knowledge-02"]),
                                (run, ["swift-01", "rn-01", "swift-03"]),
                                (lean, ["lean-01", "lean-02"])]:
                folder.mkdir(parents=True)
                cases = [dict(case_id=i, score=None) for i in ids]
                cases[0].update(score=1, evaluation_type="independent")
                (folder / "result.json").write_text(json.dumps(dict(
                    model="example", benchmark_version="0.2.0", cases=cases)))
            (results / "site-links.json").write_text(json.dumps({run.name: {"lean": lean.name, "knowledge": knowledge.name}}))
            subprocess.run([sys.executable, str(script)], check=True)
            data = json.loads((target / "dist/data.json").read_text("utf8"))
            item, = data["runs"]
            self.assertEqual(item["model_type"], "オープンウェイト")
            self.assertEqual(item["case_ids"], ["swift-01", "swift-03", "rn-01"])
            self.assertEqual(item["score"], 1)
            sections = {s["id"]: s for s in item["sections"]}
            self.assertEqual(sections["lean"]["maximum"], 8)
            self.assertEqual(sections["lean"]["tested"], 2)
            self.assertNotIn("score", sections["agent"])
            def knowledge_rows():
                detail = json.loads((target / "dist" / item["detail"]).read_text("utf8"))
                return next(s["cases"] for s in detail["sections"] if s["summary"]["id"] == "knowledge")

            self.assertFalse(knowledge_rows()[0].get("answers"))
            answers = {"1": "first", "3": "third"}
            (knowledge / "answers.json").write_text(json.dumps({"knowledge-01": answers}))
            self.assertFalse((target / "dist/compare.html").exists())
            self.assertFalse(item["has_garden"])
            (run / "experiments.json").write_text(json.dumps([dict(
                case_id="creative-01", condition="wide", repetitions=[
                    dict(number=1, answer="<html><script>alert(1)</script></html>"),
                    dict(number=2, answer="<html>unfinished"),
                ])]))
            comparison = results / "creative-02"
            comparison.mkdir()
            (comparison / "example.glb").write_bytes(b"glTF")
            result = dict(related_run=run.name, model="example", date="2026-12-18",
                          score=75, file="example.glb", title="Example", note="</script><script>")
            (comparison / "comparison.json").write_text(json.dumps({"results": [result]}))
            subprocess.run([sys.executable, str(script)], check=True)
            updated = json.loads((target / "dist/data.json").read_text("utf8"))["runs"][0]
            self.assertEqual(updated["score"], 1)
            self.assertTrue(updated["has_garden"])
            work, = json.loads((target / "dist/gardens.json").read_text("utf8"))
            self.assertEqual((work["condition"], work["number"], work["image"]), ("wide", 1, None))
            preview = (target / "dist" / work["path"]).read_text("utf8")
            self.assertIn('sandbox="allow-scripts"', preview)
            self.assertNotIn("<script>", preview)
            first, second = knowledge_rows()
            self.assertEqual(first["answers"], answers)
            self.assertFalse(second.get("answers"))
            agent = next(s for s in updated["sections"] if s["id"] == "agent")
            self.assertEqual(agent["score"], 75)
            self.assertNotIn("</script><script>", (target / "dist/compare.html").read_text("utf8"))
            self.assertEqual((target / "dist/example.glb").read_bytes(), b"glTF")
            self.assertEqual(data["default_version"], default)
            self.assertEqual(data["versions"][0], default)
            self.assertIn("0.1.0", data["versions"])
            for version, options in ((default, []), ("0.1.0", ["--version", "0.1.0"])):
                argv = ["runner", "run", "--base-url", "http://localhost", "--model", "fixture",
                        "--repeat", "1", *options]
                row = dict.fromkeys(("elapsed_seconds", "ttft_seconds", "input_tokens",
                                     "output_tokens", "prompt_tokens_per_second",
                                     "generation_tokens_per_second"))
                row["status"] = "completed"
                with patch.object(runner, "ROOT", target), patch.object(runner, "detect", return_value={}), \
                     patch.object(runner, "command", return_value="test"), patch("sys.argv", argv), \
                     patch.object(runner, "bounded_measure", return_value=("ok", row)), \
                     patch("builtins.print") as output:
                    self.assertEqual(runner.main(), 0)
                path = output.call_args.args[0]
                result = json.loads((path / "result.json").read_text("utf8"))
                self.assertEqual(result["benchmark_version"], version)
                folder = target / "benchmarks" / ("v" + version)
                cases = json.loads((folder / "manifest.json").read_text("utf8"))["cases"]
                self.assertEqual([c["case_id"] for c in result["cases"]], [c["id"] for c in cases])
