import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import creative_02 as task


class CharacterTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.src = Path(temp.name) / "source"
        self.src.write_bytes(b"test")
        self.out = Path(temp.name) / "output"
        mock = patch.dict(task.CASE, reference_git_blob=hashlib.sha1(b"blob 4\0test").hexdigest())
        mock.start()
        self.addCleanup(mock.stop)
        task.prepare(self.src, "a", self.out)

    def test_prepare(self):
        with self.assertRaises(FileExistsError):
            task.prepare(self.src, "a", self.out)
        with self.assertRaises(ValueError):
            task.identifier("../a")
        self.src.write_bytes(b"resized")
        with self.assertRaises(ValueError):
            task.reference(self.src)

    def test_inspection(self):
        meta = dict(id="a", model="demo", agent="cli", effort="", blender="5.3.1",
                    started_at="2026-12-17T10:00:00Z", finished_at="2026-12-17T10:01:00Z",
                    rounds=1, adopted_round=1)
        run = self.out / "run.json"
        run.write_text(json.dumps(meta))
        for suffix in ["build.py","character.blend","report.md"]:
            (self.out / ("a_"+suffix)).write_text("raise Exception()")
        folder = self.out / "rounds/01"
        folder.mkdir(parents=True)
        for view in task.VIEWS:
            for path in (folder, self.out):
                (path / f"a_{view}.png").write_bytes(bytes.fromhex(
                    "89504e470d0a1a0a0000000d494844520000040000000400"))
        result = task.inspect(self.out)
        self.assertIsNone(result["score"])
        self.assertEqual(result["checked_png_headers"], 10)
        self.assertEqual(result["reported_elapsed_seconds"], 60)
        run.write_text(json.dumps(dict(meta, adopted_round=2)))
        with self.assertRaises(ValueError):
            task.inspect(self.out)
        run.write_text(json.dumps(meta))
        (folder / "a_q225.png").write_bytes(b"bad")
        with self.assertRaises(ValueError):
            task.inspect(self.out)
