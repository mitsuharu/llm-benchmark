import unittest
from unittest.mock import Mock

from scripts.agent_core.single import run_trial
from scripts.agent_core.pipeline import run_pipeline
from scripts.agent_core.independent import run_independent
from scripts.agent_runner import load_manifest
from test_agent_runner import workspace, response

BUDGET=dict(timeout_seconds=300,max_output_tokens=100,max_input_tokens=50,require_usage=True,max_calls=10,max_tool_calls=10)


class ProfileTests(unittest.TestCase):
    def test_profile_inventory(self):
        p=load_manifest()["profiles"]
        self.assertEqual(p["fixed-tokens-32k"]["max_output_tokens"],32768)
        self.assertEqual(p["fixed-tokens-32k"]["max_input_tokens"],131072)
        self.assertTrue(p["fixed-tokens-32k"]["require_usage"])
        self.assertEqual(p["fixed-time-300s"]["timeout_seconds"],300)

    def test_require_usage_blocks_action_in_all_modes(self):
        for runner in (run_trial,run_pipeline,run_independent):
            w=workspace()
            call=Mock(return_value=response("finish",output=None))
            row=runner(w,{},BUDGET,None,lambda _:None,call=call)
            self.assertEqual(row["status"],"usage_unavailable")
            self.assertEqual(row["tool_call_count"],0)
            self.assertFalse(w.finished)

    def test_input_budget_cumulative_and_verified(self):
        w=workspace()
        call=Mock(side_effect=[response("list_files"),response("finish")])
        row=run_trial(w,{},BUDGET,None,lambda _:None,call=call)
        self.assertEqual(row["status"],"input_budget_overrun")
        self.assertEqual(row["input_tokens"],60)
        self.assertFalse(row["input_budget_verified"])
        self.assertEqual(row["tool_call_count"],1)
        self.assertFalse(w.finished)
        row=run_trial(workspace(),{},BUDGET,None,lambda _:None,call=Mock(return_value=response("finish")))
        self.assertTrue(row["input_budget_verified"])
        self.assertTrue(row["output_budget_verified"])
        self.assertEqual(row["status"],"completed")

    def test_per_request_cap_and_violation(self):
        w=workspace()
        call=Mock(side_effect=[response("list_files",output=10),response("finish",output=10)])
        row=run_trial(w,{"max_request_tokens":10},dict(BUDGET,max_input_tokens=100,max_request_output_tokens=20),
                      None,lambda _:None,call=call)
        self.assertEqual(row["status"],"completed")
        self.assertEqual([c.args[2] for c in call.call_args_list],[10,10])
        row=run_trial(workspace(),{"max_request_tokens":5},BUDGET,None,lambda _:None,
                      call=Mock(return_value=response("finish",output=6)))
        self.assertEqual(row["status"],"budget_overrun")
        self.assertFalse(row["output_budget_verified"])

    def test_time_profile_does_not_invent_missing_input(self):
        row=run_trial(workspace(),{},dict(BUDGET,require_usage=False),None,lambda _:None,
                      call=Mock(return_value=dict(response("finish"),input_tokens=None)))
        self.assertEqual(row["status"],"completed")
        self.assertIsNone(row["input_tokens"])
        self.assertFalse(row["input_budget_verified"])
