import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch, Mock

from scripts import agent_runner
from scripts.agent_core import client
from scripts.agent_core.single import run_trial
from scripts.agent_core.workspace import Workspace, parse_action, public_tests

ROOT = agent_runner.ROOT


def workspace():
    manifest = agent_runner.load_manifest()
    case = manifest["cases"][0]
    return Workspace(ROOT / "benchmarks/v0.2.0" / case["source_folder"], case)


def response(tool, arguments=None, output=10):
    return dict(status="completed", content=json.dumps({"tool": tool, "arguments": arguments or {}}),
                input_tokens=30, output_tokens=output)


class AgentTests(unittest.TestCase):
    def test_manifest_pins_inputs_and_legacy_version(self):
        manifest = agent_runner.load_manifest()
        self.assertEqual((ROOT / "VERSION").read_text().strip(), "0.2.0")
        self.assertEqual(sum(c["max_score"] for c in manifest["cases"]), 100)
        for c in manifest["cases"]:
            Workspace(ROOT / "benchmarks/v0.2.0" / c["source_folder"], c)

    def test_exact_name_and_conflict(self):
        w = workspace()
        original = w.snapshot()
        for path in ("../keys.py", "/keys.py", "test_legacy.py", "KEYS.py", "C:\\keys.py", []):
            result = w.execute({"tool": "write_file", "arguments": {"path": path, "content": "x", "expected_sha256": ""}}, None, 1)
            self.assertIn("error", result)
        self.assertIn("error", w.execute({"tool":"write_file","arguments":{"path":"keys.py","content":"x","expected_sha256":"bad"}}, None, 1))
        self.assertEqual(original, w.snapshot())

    def test_duplicate_action_and_nonobject_rejected(self):
        for value in ('{"tool":"finish","tool":"write_file","arguments":{}}', '[]', '{"tool":[],"arguments":{}}'):
            with self.assertRaises(ValueError):
                parse_action(value)

    def test_single_edit_and_finish(self):
        w = workspace()
        sha = hashlib.sha256(w.files["keys.py"].encode()).hexdigest()
        call = Mock(side_effect=[response("read_file", {"path":"keys.py"}), response("write_file", {
            "path":"keys.py","content":"# fixture only\n","expected_sha256":sha}), response("finish")])
        checkpoints = []
        budget = {"timeout_seconds":300,"max_output_tokens":100,"max_calls":4,"max_tool_calls":4}
        row = run_trial(w, {}, budget, None, checkpoints.append, call=call)
        self.assertEqual(row["status"], "completed")
        self.assertEqual(row["output_tokens"], 30)
        self.assertEqual(row["input_tokens"], 90)
        self.assertEqual(row["tool_call_count"], 3)
        self.assertEqual(checkpoints[-1]["keys.py"], "# fixture only\n")
        self.assertEqual([c.args[2] for c in call.call_args_list], [100,90,80])

    def test_missing_usage_consumes_reservation(self):
        w = workspace()
        call = Mock(return_value=response("list_files", output=None))
        row = run_trial(w, {}, {"timeout_seconds":300,"max_output_tokens":100,"max_calls":4,"max_tool_calls":4},
                        None, lambda _: None, call=call)
        self.assertEqual(row["status"], "budget_limit")
        self.assertEqual(row["charged_output_tokens"], 100)
        self.assertIsNone(row["output_tokens"])
        self.assertFalse(row["output_budget_verified"])
        self.assertEqual(call.call_count, 1)

    def test_overrun_and_timeout(self):
        budget = {"timeout_seconds":300,"max_output_tokens":100,"max_calls":4,"max_tool_calls":4}
        for answer, expected in ((response("finish",output=101),"budget_overrun"), ({"status":"timeout"},"timeout")):
            w = workspace()
            row = run_trial(w, {}, budget, None, lambda _: None, call=Mock(return_value=answer))
            self.assertEqual(row["status"], expected)
            self.assertFalse(w.finished)

    def test_public_test_no_private_tests_or_mount(self):
        w = workspace()
        mock = Mock(return_value={"status":"passed"})
        w.execute({"tool":"run_public_tests","arguments":{}}, "fake", 1, tester=mock)
        self.assertEqual(set(mock.call_args.args[0]), {"test_legacy.py", *w.editable})
        with patch("scripts.agent_core.workspace.subprocess.run", return_value=Mock(returncode=0)) as run:
            self.assertEqual(public_tests(w.snapshot(), "sha256:"+"0"*64, 1)["status"], "passed")
            argv = run.call_args.args[0]
            self.assertIn("--network=none", argv)
            self.assertIn("--read-only", argv)
            self.assertNotIn("-v", argv)
            self.assertNotIn("--mount", argv)
            self.assertEqual(run.call_args.kwargs["timeout"], 1)

    def test_sse_extracts_usage_and_ignores_reasoning(self):
        import io
        stream = io.BytesIO(b'data: {"choices":[{"delta":{"reasoning_content":"private","content":"hello"}}]}\n'
                            b'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n'
                            b'data: {"usage":{"prompt_tokens":5,"completion_tokens":7}}\n'
                            b'data: [DONE]\n')
        with patch("scripts.agent_core.client.urllib.request.build_opener") as opener:
            opener.return_value.open.return_value = stream
            r = client.request({"model":"fixture","base_url":"http://localhost/v1"}, [], 100, 1)
        self.assertEqual(r, {"status":"completed","content":"hello","input_tokens":5,"output_tokens":7})

    def test_http_worker_and_deadline(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from threading import Thread, Event
        slow = Event()
        release = Event()

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                if slow.is_set():
                    release.wait(3)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                self.wfile.write(b'data: {"choices":[{"delta":{"content":"ok"},"finish_reason":"stop"}]}\n'
                                 b'data: {"usage":{"prompt_tokens":1,"completion_tokens":2}}\n'
                                 b'data: [DONE]\n')

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            config = {"base_url": "http://127.0.0.1:" + str(server.server_port) + "/v1", "model":"fixture"}
            result = client.bounded_request(config, [], 100, 5)
            self.assertEqual(result["content"], "ok")
            self.assertEqual(result["output_tokens"], 2)
            slow.set()
            result = client.bounded_request(config, [], 100, 0.4)
            self.assertEqual(result["status"], "timeout")
        finally:
            release.set()
            server.shutdown()
            server.server_close()
            thread.join()

    def test_result_and_checkpoint_layout(self):
        from types import SimpleNamespace
        import shutil
        manifest = agent_runner.load_manifest()
        case = manifest["cases"][0]
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            dest = root / "benchmarks/v0.2.0" / case["source_folder"]
            dest.parent.mkdir(parents=True)
            shutil.copytree(ROOT / "benchmarks/v0.2.0" / case["source_folder"], dest)
            args = SimpleNamespace(case=case["id"], profile="pilot", repeat=2)

            def fake_trial(w, config, budget, image, checkpoint):
                checkpoint(w.snapshot())
                return {"status":"completed","score":None,"output_tokens":None}

            with patch.object(agent_runner, "ROOT", root), patch.object(agent_runner, "load_manifest", return_value=manifest), \
                 patch.object(agent_runner, "run_trial", side_effect=fake_trial), patch.object(agent_runner, "detect", return_value={}), \
                 patch.object(agent_runner, "git_commit", return_value="fixture"), patch("builtins.print"):
                agent_runner.run(args, {"model":"fixture","base_url":"http://secret-local/v1"}, None)
            out, = (root / "local-runs/agent").iterdir()
            data = json.loads((out / "result.json").read_text())
            answers = json.loads((out / "answers.json").read_text())
            self.assertFalse(data["official"])
            self.assertEqual([r["number"] for r in data["cases"][0]["repetitions"]], [1,2])
            self.assertEqual(set(answers[case["id"]]), {"1","2"})
            self.assertIsNone(data["total"])
            self.assertNotIn("secret-local", (out / "result.json").read_text())
            self.assertEqual(json.loads(answers[case["id"]]["1"]), json.loads((out / (case["id"]+"-1.json")).read_text()))

    def test_config_rejects_secret_in_url(self):
        for url in ["file:///etc/passwd","http://user:pass@localhost/v1","http://localhost/?key=secret"]:
            with self.assertRaises(ValueError):
                client.validate_config({"model":"fixture","base_url":url})


if __name__ == "__main__":
    unittest.main()
