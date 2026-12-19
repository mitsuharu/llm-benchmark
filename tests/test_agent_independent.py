import hashlib
import json
from unittest import TestCase
from unittest.mock import Mock

from scripts.agent_core.independent import run_independent
from test_agent_runner import response, workspace

BUDGET = dict(timeout_seconds=300, max_output_tokens=100, max_calls=16, max_tool_calls=16)


class IndependentTests(TestCase):
    def test_candidates_are_independent_and_selector_is_budgeted(self):
        w = workspace()
        original = w.snapshot()
        sha = hashlib.sha256(original["keys.py"].encode()).hexdigest()
        replies = []
        for i in range(1,4):
            replies += [response("write_file", {"path":"keys.py","content":f"# fixture {i}", "expected_sha256":sha}, output=5),
                        response("finish", output=2)]
        replies += [response("read_candidate", {"id":"candidate-2","path":"keys.py"}, output=5),
                    response("select_candidate", {"id":"candidate-2"}, output=5)]
        observed = []
        checkpoints = []

        def call(config, messages, reserve, timeout):
            observed.append((json.loads(json.dumps(messages)), reserve))
            return replies.pop(0)

        row = run_independent(w, {}, BUDGET, None, checkpoints.append, call=call)
        self.assertTrue(w.finished)
        self.assertEqual(row["status"], "completed")
        self.assertEqual(row["selected_candidate"], "candidate-2")
        self.assertEqual(w.files["keys.py"], "# fixture 2")
        self.assertEqual(row["charged_output_tokens"], 31)
        self.assertEqual([v[1] for v in observed], [25,20,43,38,61,56,79,74])
        for i in (0,2,4):
            self.assertEqual(len(observed[i][0]), 2)
        self.assertNotIn("# fixture 1", observed[2][0][1]["content"])
        self.assertEqual(checkpoints[-1]["keys.py"], "# fixture 2")
        self.assertEqual(checkpoints[0], original)

    def test_selector_cannot_edit_or_select_failed_candidate(self):
        w = workspace()
        original = w.snapshot()
        call = Mock(side_effect=[{"status":"truncated","output_tokens":5,"input_tokens":1},
                                 response("finish", output=5), response("finish", output=5),
                                 response("write_file", {"path":"keys.py","content":"bad","expected_sha256":"bad"},output=5),
                                 response("select_candidate", {"id":"candidate-1"}, output=5),
                                 response("select_candidate", {"id":"candidate-3"}, output=5)])
        row = run_independent(w, {}, BUDGET, None, lambda _:None, call=call)
        self.assertEqual(row["status"], "completed")
        self.assertEqual(row["selected_candidate"], "candidate-3")
        self.assertEqual(w.snapshot(), original)
        self.assertEqual([e["tool_status"] for e in row["events"][-3:]], ["rejected","rejected","selected"])

    def test_no_candidate_and_timeout_no_final(self):
        w = workspace()
        call = Mock(return_value={"status":"truncated","output_tokens":4,"input_tokens":1})
        row = run_independent(w, {}, BUDGET, None, lambda _:None, call=call)
        self.assertEqual(row["status"], "no_candidate")
        self.assertFalse(w.finished)
        self.assertIsNone(row["selected_candidate"])
        call = Mock(side_effect=[response("finish", output=5), response("finish", output=5),
                                 response("finish", output=5), {"status":"timeout"}])
        row = run_independent(w, {}, BUDGET, None, lambda _:None, call=call)
        self.assertEqual(row["status"], "timeout")
        self.assertFalse(w.finished)
        self.assertIsNone(row["selected_candidate"])
