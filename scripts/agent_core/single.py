"""Single-agent pilot with a shared hard request reservation and monotonic clock."""
import time

from .client import bounded_request
from .session import Trial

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


SINGLE_TOOLS = {"list_files", "read_file", "write_file", "run_public_tests", "finish"}


def run_trial(workspace, config, budget, image, checkpoint, call=bounded_request, clock=time.monotonic):
    trial = Trial(config, budget, image, call, clock)
    checkpoint(workspace.snapshot())
    status, _ = trial.phase(workspace, checkpoint, role="single", system=SYSTEM,
                            brief=workspace.files["task.md"], allowed=SINGLE_TOOLS)
    return trial.result(status)
