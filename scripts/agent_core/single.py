"""Single-agent pilot with a shared hard request reservation and monotonic clock."""
import json
import time

from .client import bounded_request, nonnegative
from .workspace import parse_action

SYSTEM = """あなたは保守開発の受験者です。Python 3.12標準ライブラリのみ。
仕様を読み、実装ファイルを修正し、必要に応じ公開テストを実行してください。
各応答はJSONオブジェクト1個だけ（コードフェンスなし）:
{"tool":"list_files","arguments":{}}
{"tool":"read_file","arguments":{"path":"ファイル名"}}
{"tool":"write_file","arguments":{"path":"ファイル名","content":"変更後の全ソース","expected_sha256":"read_fileで得たSHA-256"}}
{"tool":"run_public_tests","arguments":{}}
{"tool":"finish","arguments":{}}
テスト・試験環境の検出・組込み関数改変・外部I/Oは禁止。finishで現在のファイルを提出。
採点器へのアクセスはできません。テストの実行結果がunavailableなら未検証です。
"""


def run_trial(workspace, config, budget, image, checkpoint, call=bounded_request, clock=time.monotonic):
    start = clock()
    deadline = start + budget["timeout_seconds"]
    messages = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": workspace.files["task.md"]}]
    calls = tools = charged = 0
    totals = {"input_tokens": 0, "output_tokens": 0}
    trace = []
    status = "budget_limit"
    checkpoint(workspace.snapshot())
    while calls < budget["max_calls"] and tools < budget["max_tool_calls"] and charged < budget["max_output_tokens"]:
        left = deadline - clock()
        if left <= 0:
            status = "timeout"
            break
        reserve = budget["max_output_tokens"] - charged
        calls += 1
        result = call(config, messages, reserve, left)
        observed = {k: nonnegative(result.get(k)) for k in totals}
        for k, value in observed.items():
            totals[k] = totals[k] + value if totals[k] is not None and value is not None else None
        # Missing usage cannot release reserved tokens.
        charged += reserve if observed["output_tokens"] is None else observed["output_tokens"]
        event = {"call": calls, "elapsed_seconds": clock() - start,
                 "status": result.get("status"), **observed}
        trace.append(event)
        if charged > budget["max_output_tokens"]:
            status = "budget_overrun"
            break
        if clock() >= deadline:
            status = "timeout"
            break
        if result.get("status") != "completed":
            status = result.get("status") or "api_error"
            break
        content = result.get("content", "")
        try:
            action = parse_action(content)
        except (ValueError, TypeError, RecursionError):
            event["action"] = "invalid_json"
            messages.extend([{"role": "assistant", "content": content},
                             {"role": "user", "content": "JSON形式が不正です。ツール操作1個を返してください。"}])
            continue
        tools += 1
        output = workspace.execute(action, image, deadline - clock())
        event["action"] = action["tool"] if action["tool"] in (
            "list_files", "read_file", "write_file", "run_public_tests", "finish") else "invalid"
        event["tool_status"] = output.get("status", "rejected" if "error" in output else "ok")
        checkpoint(workspace.snapshot())
        if event["tool_status"] in ("cleanup_error", "infrastructure_error"):
            status = "infrastructure_error"
            break
        if clock() >= deadline:
            status = "timeout"
            break
        if workspace.finished:
            status = "completed"
            break
        messages.extend([{"role": "assistant", "content": content},
                         {"role": "user", "content": json.dumps(output, ensure_ascii=False)}])
    return dict(status=status, elapsed_seconds=clock()-start, llm_call_count=calls,
                tool_call_count=tools, charged_output_tokens=charged,
                output_budget_verified=totals["output_tokens"] is not None and charged <= budget["max_output_tokens"],
                **totals, score=None, evaluation_type=None, events=trace)
