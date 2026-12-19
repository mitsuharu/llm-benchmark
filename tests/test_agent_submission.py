import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch, Mock

from scripts import agent_grade, agent_submission, agent_validate
from test_agent_grade import fixture, IMAGE


class SubmissionTests(unittest.TestCase):
    def test_stage_only_reviewed_files_and_preserve_existing(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root/"local"
            src.mkdir()
            fixture(src, repeat=1)
            report=agent_grade.evaluate(src,IMAGE,Mock(return_value={"score":10}))
            grade=src/"grade-local.json"
            grade.write_text(json.dumps(report))
            (src/"private.log").write_text("not for publication")
            with patch.object(agent_submission,"ROOT",root):
                target=agent_submission.stage(src,grade,"pilot-example")
                self.assertEqual({p.name for p in target.iterdir()},
                    {"result.json","answers.json","grade.json","publication.json","maint-01-1.json"})
                agent_validate.validate_public(target)
                with self.assertRaises(FileExistsError):
                    agent_submission.stage(src,grade,"pilot-example")
                self.assertTrue((target/"publication.json").exists())

    def test_reject_grade_change_and_path_traversal(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=root/"local"
            src.mkdir()
            fixture(src, repeat=1)
            report=agent_grade.evaluate(src,IMAGE,Mock(return_value={"score":10}))
            grade=src/"grade-local.json"
            report["cases"][0]["score"]=20
            grade.write_text(json.dumps(report))
            with patch.object(agent_submission,"ROOT",root):
                with self.assertRaises(ValueError):
                    agent_submission.stage(src,grade,"bad-score")
                with self.assertRaises(ValueError):
                    agent_submission.stage(src,grade,"../bad")
            self.assertFalse((root/"results").exists())

    def test_validate_rejects_extra_file(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=root/"local"
            src.mkdir()
            fixture(src, repeat=1)
            report=agent_grade.evaluate(src,IMAGE,Mock(return_value={"score":10}))
            grade=src/"grade-local.json"
            grade.write_text(json.dumps(report))
            with patch.object(agent_submission,"ROOT",root):
                target=agent_submission.stage(src,grade,"valid")
            (target/"unexpected.log").write_text("should not publish")
            with self.assertRaises(ValueError):
                agent_validate.validate_public(target)
