import json
import os
import io
from unittest import TestCase
from unittest.mock import Mock, patch

from scripts.agent_core.client import request
from scripts.agent_core.model_config import validate_team_config,public_configuration,connection_for_role
from scripts.agent_core.pipeline import run_pipeline
from test_agent_runner import response, workspace


def team():
    return dict(models={
        "large":{"base_url":"http://private-host:8080/v1","model":"large","host_id":"r9700"},
        "small":{"base_url":"http://another-host:8080/v1","model":"small","api_key_env":"SMALL_KEY",
                 "max_request_tokens":10,"host_id":"rtx4070"}
    }, default_model="large",roles={"coder":"small","reviewer":"large"})


class RoleModelTests(TestCase):
    def test_flat_config_compatible_and_team_redacted(self):
        flat={"base_url":"http://example/v1","model":"fixture"}
        self.assertEqual(validate_team_config(flat),flat)
        self.assertEqual(public_configuration(flat,"pipeline")["model"]["model"],"fixture")
        config=validate_team_config(team())
        summary=public_configuration(config,"pipeline")
        self.assertIsNone(summary["model"])
        self.assertEqual(summary["roles"],{"planner":"large","coder":"small","reviewer":"large","repair":"small"})
        serialized=json.dumps(summary)
        self.assertNotIn("private-host",serialized)
        self.assertNotIn("another-host",serialized)
        self.assertNotIn("SMALL_KEY",serialized)
        self.assertIsNone(connection_for_role(config,"planner")[1]["api_key_env"])

    def test_invalid_config_rejected(self):
        for changes in ({"default_model":"missing"}, {"default_model":[]}, {"roles":{"unknown":"small"}},
                        {"roles":{"coder":"missing"}}):
            config=team()
            config.update(changes)
            with self.assertRaises(ValueError):
                validate_team_config(config)

    def test_role_routing_and_shared_budget(self):
        budget=dict(timeout_seconds=300,max_output_tokens=100,max_calls=8,max_tool_calls=8)
        call=Mock(side_effect=[response("handoff",{"note":"plan"},output=5),response("finish",output=5),
                               response("handoff",{"note":"review"},output=5),response("finish",output=5)])
        row=run_pipeline(workspace(),validate_team_config(team()),budget,None,lambda _:None,call=call)
        self.assertEqual(row["status"],"completed")
        self.assertEqual([c.args[0]["model"] for c in call.call_args_list],["large","small","large","small"])
        self.assertEqual([c.args[2] for c in call.call_args_list],[20,10,70,10])
        self.assertEqual(row["output_tokens"],20)
        self.assertEqual([p["model_key"] for p in row["phases"]],["large","small","large","small"])
        self.assertEqual([e["model_key"] for e in row["events"]],["large","small","large","small"])

    def test_team_does_not_forward_default_key(self):
        config=validate_team_config(team())
        with patch.dict(os.environ,{"BENCHMARK_API_KEY":"shared-secret","SMALL_KEY":"small-secret"}):
            for role,expected in (("planner",None),("coder","Bearer small-secret")):
                stream=io.BytesIO(b'data: {"choices":[{"finish_reason":"stop"}]}\n\ndata: [DONE]\n')
                with patch("scripts.agent_core.client.urllib.request.build_opener") as opener:
                    opener.return_value.open.return_value=stream
                    request(connection_for_role(config,role)[1],[],10,1)
                    req=opener.return_value.open.call_args.args[0]
                    self.assertEqual(req.get_header("Authorization"),expected)
