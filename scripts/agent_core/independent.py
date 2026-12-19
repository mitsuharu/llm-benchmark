"""Independent candidates, with a budgeted selector using public information only."""
from copy import deepcopy
import time

from .client import bounded_request
from .session import Trial
from .single import SINGLE_TOOLS, SYSTEM
from .workspace import digest

SELECT_TOOLS = {"list_candidates", "read_candidate", "test_candidate", "select_candidate"}
SELECT_SYSTEM = """あなたは保守開発の候補選択担当。公開仕様と候補の実装・公開テストだけで判断する。
各応答はJSONオブジェクト1個だけ（コードフェンスなし）。
{"tool":"list_candidates","arguments":{}}
{"tool":"read_candidate","arguments":{"id":"candidate-1","path":"ファイル名"}}
{"tool":"test_candidate","arguments":{"id":"candidate-1"}}
{"tool":"select_candidate","arguments":{"id":"candidate-1"}}
候補の変更は禁止。採点器や非提示の追加テストは使用できない。
公開テストがunavailableなら未検証。最後に選択可能な候補を1つ選ぶ。
"""


class Selector:
    def __init__(self, original, candidates):
        self.original = original
        self.candidates = candidates
        self.finished = False
        self.selected = None

    def snapshot(self):
        return self.original.snapshot()

    def execute(self, action, image, remaining):
        tool, args = action["tool"], action["arguments"]
        if tool == "list_candidates" and not args:
            return {"candidates": {key: list(w.snapshot()) for key, w in self.candidates.items()}}
        key = args.get("id")
        if not isinstance(key, str) or key not in self.candidates:
            return {"error": "invalid candidate"}
        w = self.candidates[key]
        if tool == "read_candidate" and set(args) == {"id", "path"}:
            return w.execute({"tool":"read_file", "arguments":{"path":args["path"]}}, image, remaining)
        if tool == "test_candidate" and set(args) == {"id"}:
            return w.execute({"tool":"run_public_tests","arguments":{}}, image, remaining)
        if tool == "select_candidate" and set(args) == {"id"}:
            self.original.files.update(w.snapshot())
            self.original.finished = True
            self.finished = True
            self.selected = key
            return {"status":"selected", "candidate_id":key}
        return {"error":"invalid selection operation"}


def run_independent(workspace, config, budget, image, checkpoint, call=bounded_request,
                    clock=time.monotonic, candidate_checkpoint=None):
    trial = Trial(config, budget, image, call, clock)
    checkpoint(workspace.snapshot())
    candidates = {}
    records = []
    task = workspace.files["task.md"]
    for index in range(1, 4):
        candidate_id = f"candidate-{index}"
        candidate = deepcopy(workspace)

        def save(files):
            if candidate_checkpoint is not None:
                candidate_checkpoint(candidate_id, files)

        save(candidate.snapshot())
        status, _ = trial.phase(candidate, save, role=candidate_id, system=SYSTEM,
                                brief=task, allowed=SINGLE_TOOLS,
                                ceiling=budget["max_output_tokens"] * index // 4)
        records.append(dict(id=candidate_id, status=status,
                            artifact_hashes={k:digest(v) for k,v in candidate.snapshot().items()}))
        if status == "completed":
            candidates[candidate_id] = candidate
        if status in ("timeout","infrastructure_error","budget_overrun","api_error","request_limit","response_limit","input_budget_overrun","usage_unavailable"):
            return dict(trial.result(status), candidates=records, selected_candidate=None)
    if not candidates:
        return dict(trial.result("no_candidate"), candidates=records, selected_candidate=None)
    if trial.calls >= budget["max_calls"] or trial.tools >= budget["max_tool_calls"]:
        return dict(trial.result("budget_limit"), candidates=records, selected_candidate=None)
    selector = Selector(workspace, candidates)
    status, _ = trial.phase(selector, checkpoint, role="selector", system=SELECT_SYSTEM,
                            brief=task + "\n選択可能な候補: " + ", ".join(candidates), allowed=SELECT_TOOLS)
    if status != "completed":
        workspace.finished = False
    return dict(trial.result(status), candidates=records, selected_candidate=selector.selected)
