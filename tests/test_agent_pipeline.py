import hashlib
import json
from unittest import TestCase
from unittest.mock import Mock

from scripts.agent_core.pipeline import run_pipeline
from test_agent_runner import workspace, response


def handoff(note, output=5):
    return response("handoff", {"note": note}, output=output)


BUDGET = dict(timeout_seconds=300, max_output_tokens=100, max_calls=10, max_tool_calls=10)


class PipelineTests(TestCase):
    def test_contexts_handoff_and_shared_budget(self):
        w = workspace()
        original_hash = hashlib.sha256(w.files["keys.py"].encode()).hexdigest()
        edited = "# handwritten test fixture\n"
        requests = []
        replies = iter([response("read_file", {"path":"keys.py"}, output=5), handoff("plan"),
                        response("write_file", {"path":"keys.py","content":edited,"expected_sha256":original_hash}, output=12),
                        response("finish", output=5), handoff("review"), response("finish", output=4)])

        def call(config, messages, reserve, timeout):
            requests.append((json.loads(json.dumps(messages)), reserve))
            return next(replies)

        checkpoints = []
        row = run_pipeline(w, {}, BUDGET, None, checkpoints.append, call=call)
        self.assertEqual(row["status"], "completed")
        self.assertTrue(w.finished)
        self.assertEqual(w.files["keys.py"], edited)
        self.assertEqual(row["output_tokens"], 36)
        self.assertEqual(row["charged_output_tokens"], 36)
        self.assertEqual(row["llm_call_count"], 6)
        self.assertEqual([r[1] for r in requests], [20,15,50,38,53,68])
        self.assertEqual([r["role"] for r in row["phases"]], ["planner","coder","reviewer","repair"])
        self.assertEqual(len(requests[2][0]), 2)
        self.assertIn("plan", requests[2][0][1]["content"])
        self.assertEqual(len(requests[4][0]), 2)
        self.assertEqual(len(requests[5][0]), 2)
        self.assertIn("review", requests[5][0][1]["content"])
        self.assertNotIn('"plan"', json.dumps(row["events"]))
        self.assertEqual(checkpoints[-1]["keys.py"], edited)

    def test_readonly_role_rejects_writes_and_finish(self):
        w = workspace()
        original = w.snapshot()
        call = Mock(side_effect=[response("write_file", {"path":"keys.py","content":"bad","expected_sha256":hashlib.sha256(w.files["keys.py"].encode()).hexdigest()}, output=2),
                                 response("finish", output=2), handoff("plan"),
                                 response("finish", output=2), handoff("review"), response("finish", output=2)])
        row = run_pipeline(w, {}, BUDGET, None, lambda _: None, call=call)
        self.assertEqual(row["status"], "completed")
        self.assertEqual(w.snapshot(), original)
        self.assertEqual([e["tool_status"] for e in row["events"][:2]], ["rejected","rejected"])

    def test_stage_overrun_stops_team(self):
        w = workspace()
        call = Mock(return_value=handoff("plan", output=21))
        row = run_pipeline(w, {}, BUDGET, None, lambda _: None, call=call)
        self.assertEqual(row["status"], "budget_overrun")
        self.assertFalse(row["output_budget_verified"])
        self.assertFalse(w.finished)
        self.assertEqual(call.call_count, 1)

    def test_missing_usage_reserves_stage_and_keeps_null(self):
        w = workspace()
        call = Mock(side_effect=[handoff("plan", output=None), response("finish", output=5),
                                 handoff("review"), response("finish", output=4)])
        row = run_pipeline(w, {}, BUDGET, None, lambda _: None, call=call)
        self.assertEqual(row["status"], "completed")
        self.assertEqual(row["charged_output_tokens"], 34)
        self.assertIsNone(row["output_tokens"])
        self.assertFalse(row["output_budget_verified"])

    def test_reviewer_timeout_is_not_completed_submission(self):
        w = workspace()
        call = Mock(side_effect=[handoff("plan"), response("finish"), {"status":"timeout"}])
        row = run_pipeline(w, {}, BUDGET, None, lambda _: None, call=call)
        self.assertEqual(row["status"], "timeout")
        self.assertFalse(w.finished)
        self.assertEqual(len(row["phases"]), 3)

    def test_team_call_limit_not_reset(self):
        w = workspace()
        call = Mock(side_effect=[handoff("plan"), response("finish")])
        row = run_pipeline(w, {}, dict(BUDGET, max_calls=2), None, lambda _: None, call=call)
        self.assertEqual(row["status"], "budget_limit")
        self.assertEqual(row["llm_call_count"], 2)
        self.assertFalse(w.finished)
