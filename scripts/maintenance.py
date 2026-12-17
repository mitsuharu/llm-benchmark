"""Build the same self-contained input for API and CLI maintenance trials."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "benchmarks/v0.2.0"
CASES = {c["id"]: c for c in json.loads((ROOT / "manifest.json").read_text("utf8"))["maintenance_cases"]}


def prompt(case_id):
    case = CASES[case_id]
    folder = ROOT / case["folder"]
    parts = [(folder / "task.md").read_text("utf8").strip(),
             "Python 3.12標準ライブラリのみ。既存テストは変更不可。実装ファイル "
             + "、".join(case["files"]) +
             " のファイル名をキー、変更後の各ファイルの全ソースを文字列値とするJSONオブジェクトのみを返す。"
             "変更不要の実装ファイルも含める。テスト、外部I/O、試験環境の検出、組込み関数やテストの改変は禁止。"]
    for name in [*case["files"], "test_legacy.py"]:
        parts.append(name + "\n```python\n" + (folder / name).read_text("utf8").strip() + "\n```")
    return "\n\n".join(parts) + "\n"
