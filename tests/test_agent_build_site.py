import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch, Mock

from scripts import agent_grade, agent_submission, agent_build_site
from test_agent_grade import fixture, IMAGE


class BuildTests(unittest.TestCase):
    def test_agent_data_separate_and_deleted_runs_removed(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            source=root/"local"
            source.mkdir()
            fixture(source,repeat=1)
            data=json.loads((source/"result.json").read_text())
            data["profile"]="pilot"
            data["cases"][0]["repetitions"][0]["elapsed_seconds"]=12
            (source/"result.json").write_text(json.dumps(data))
            grade=source/"grade-local.json"
            grade.write_text(json.dumps(agent_grade.evaluate(source,IMAGE,Mock(return_value={"score":10}))))
            with patch.object(agent_submission,"ROOT",root):
                target=agent_submission.stage(source,grade,"example")
            (root/"dist").mkdir()
            legacy=root/"dist/data.json"
            legacy.write_text("model data unchanged")
            agent_build_site.build(root)
            listing=json.loads((root/"dist/agent/data.json").read_text())
            row,=listing["runs"]
            self.assertFalse(row["official"])
            self.assertEqual(row["completed_trials"],1)
            self.assertIsNone(row["score"])
            self.assertEqual(row["median_elapsed_seconds"],12)
            self.assertEqual(legacy.read_text(),"model data unchanged")
            detail=root/"dist/agent"/row["detail"]
            self.assertTrue(detail.is_file())
            import shutil
            shutil.rmtree(target)
            agent_build_site.build(root)
            self.assertFalse(detail.exists())
            self.assertEqual(json.loads((root/"dist/agent/data.json").read_text())["runs"],[])

    def test_incomplete_trial_set_has_no_median(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            source=root/"local"
            source.mkdir()
            data=fixture(source,repeat=1)
            data["cases"][0]["repeat"]=3
            data["cases"][0]["repetitions"][0]["elapsed_seconds"]=10
            (source/"result.json").write_text(json.dumps(data))
            grade=source/"grade-local.json"
            grade.write_text(json.dumps(agent_grade.evaluate(source,IMAGE,Mock(return_value={"score":10}))))
            with patch.object(agent_submission,"ROOT",root):
                agent_submission.stage(source,grade,"partial")
            agent_build_site.build(root)
            row,=json.loads((root/"dist/agent/data.json").read_text())["runs"]
            self.assertEqual(row["planned_trials"],3)
            self.assertEqual(row["recorded_trials"],1)
            self.assertIsNone(row["median_elapsed_seconds"])
