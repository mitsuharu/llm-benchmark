"""One trusted, sequential budget ledger shared across role sessions."""
import json
import time

from .client import bounded_request, nonnegative
from .model_config import connection_for_role
from .workspace import parse_action

TOOLS = {"list_files", "read_file", "write_file", "run_public_tests", "finish", "handoff",
         "list_candidates", "read_candidate", "test_candidate", "select_candidate"}
MAX_HANDOFF = 8192


class Trial:
    def __init__(self, config, budget, image, call=bounded_request, clock=time.monotonic):
        self.config, self.budget, self.image = config, budget, image
        self.call, self.clock = call, clock
        self.start = clock()
        self.deadline = self.start + budget["timeout_seconds"]
        self.calls = self.tools = self.charged = self.known_input = 0
        self.totals = {"input_tokens": 0, "output_tokens": 0}
        self.events = []
        self.phases = []

    def phase(self, workspace, checkpoint, *, role, system, brief, allowed, ceiling=None):
        """Ceiling is cumulative team spend, not a fresh role budget."""
        limit = min(self.budget["max_output_tokens"], ceiling if ceiling is not None
                    else self.budget["max_output_tokens"])
        model_key, connection = connection_for_role(self.config, role)
        messages = [{"role": "system", "content": system}, {"role": "user", "content": brief}]
        workspace.finished = False
        start = self.clock()
        initial_charge = self.charged
        note = None
        status = "budget_limit"
        while (self.calls < self.budget["max_calls"] and self.tools < self.budget["max_tool_calls"]
               and self.charged < limit):
            left = self.deadline - self.clock()
            if left <= 0:
                status = "timeout"
                break
            reserve = min(limit - self.charged, self.budget.get("max_request_output_tokens", limit),
                          connection.get("max_request_tokens", limit))
            self.calls += 1
            result = self.call(connection, messages, reserve, left)
            observed = {k: nonnegative(result.get(k)) for k in self.totals}
            self.known_input += observed["input_tokens"] or 0
            for k, value in observed.items():
                self.totals[k] = self.totals[k] + value if self.totals[k] is not None and value is not None else None
            self.charged += reserve if observed["output_tokens"] is None else observed["output_tokens"]
            event = {"call": self.calls, "role": role, "model_key": model_key, "elapsed_seconds": self.clock()-self.start,
                     "status": result.get("status"), **observed}
            self.events.append(event)
            if self.charged > limit or (observed["output_tokens"] is not None and observed["output_tokens"] > reserve):
                status = "budget_overrun"
                break
            if self.clock() >= self.deadline:
                status = "timeout"
                break
            if self.budget.get("max_input_tokens") is not None and self.known_input > self.budget["max_input_tokens"]:
                status = "input_budget_overrun"
                break
            if result.get("status") != "completed":
                status = result.get("status") or "api_error"
                break
            if self.budget.get("require_usage") and any(v is None for v in observed.values()):
                status = "usage_unavailable"
                break
            content = result.get("content", "")
            try:
                action = parse_action(content)
            except (ValueError, TypeError, RecursionError):
                event["action"] = "invalid_json"
                messages.extend([{"role": "assistant", "content": content},
                                 {"role": "user", "content": "JSON形式が不正です。ツール操作1個を返してください。"}])
                continue
            self.tools += 1
            tool = action["tool"]
            if tool not in allowed:
                output = {"error": "role operation denied"}
            elif tool == "handoff":
                args = action["arguments"]
                value = args.get("note")
                try:
                    valid = (set(args) == {"note"} and isinstance(value, str) and bool(value.strip())
                             and 0 < len(value.encode("utf8")) <= MAX_HANDOFF)
                except UnicodeError:
                    valid = False
                if valid:
                    note = value
                    output = {"status": "handoff"}
                    event["handoff_bytes"] = len(value.encode("utf8"))
                else:
                    output = {"error": "invalid handoff"}
            else:
                output = workspace.execute(action, self.image, self.deadline-self.clock())
            event["action"] = tool if tool in TOOLS else "invalid"
            event["tool_status"] = output.get("status", "rejected" if "error" in output else "ok")
            if tool == "select_candidate" and event["tool_status"] == "selected":
                event["candidate_id"] = output["candidate_id"]
            checkpoint(workspace.snapshot())
            if event["tool_status"] in ("cleanup_error", "infrastructure_error"):
                status = "infrastructure_error"
                break
            if self.clock() >= self.deadline:
                status = "timeout"
                break
            if workspace.finished or note is not None:
                status = "completed"
                break
            messages.extend([{"role": "assistant", "content": content},
                             {"role": "user", "content": json.dumps(output, ensure_ascii=False)}])
        if status == "budget_limit" and self.clock() >= self.deadline:
            status = "timeout"
        self.phases.append(dict(role=role, model_key=model_key, status=status, elapsed_seconds=self.clock()-start,
                                charged_output_tokens=self.charged-initial_charge,
                                ceiling_output_tokens=limit))
        return status, note

    def result(self, status):
        return dict(status=status, elapsed_seconds=self.clock()-self.start, llm_call_count=self.calls,
                    tool_call_count=self.tools, charged_output_tokens=self.charged,
                    output_budget_verified=(self.totals["output_tokens"] is not None
                                            and self.charged <= self.budget["max_output_tokens"]
                                            and status != "budget_overrun"),
                    observed_input_tokens_lower_bound=self.known_input,
                    input_budget_verified=(None if self.budget.get("max_input_tokens") is None else
                                          self.totals["input_tokens"] is not None and
                                          self.totals["input_tokens"] <= self.budget["max_input_tokens"]),
                    **self.totals, score=None, evaluation_type=None, events=self.events, phases=self.phases)
