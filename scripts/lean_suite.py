"""Shared Lean inputs for API and CLI pilots."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "benchmarks/v0.2.0"
CASES = {c["id"]: c for c in json.loads((ROOT / "manifest.json").read_text("utf8"))["lean_cases"]}
IMAGE = "llm-benchmark-lean:4.19.0"


def source(key, name):
    return (ROOT / CASES[key]["folder"] / name).read_text("utf8")


def prompt(key):
    names = CASES[key]["files"]
    text = [
        source(key, "task.md").strip(),
        "Lean 4.19.0、Stdのみ（Mathlibなし）。各ファイルはSharedだけをimportして独立に検証される。"
        "他方の定理は使えない。ファイル名 " + " と ".join(names) +
        " をキー、各 -- PROOF の代わりに入れるタクティク列を文字列値にしたJSONオブジェクトだけを返す。"
        "先頭のbyは不要。複数行はJSONの改行エスケープを用い、相対インデントを保つ。"
        "補題は証明内のhaveで示す。コメント、文字列リテラル、コマンド、メタプログラム、外部I/O、"
        "定理や設定の変更、sorry、admit、追加公理は禁止。既定のハートビート上限を使用する。"
    ]
    for name in ["Shared.lean", *names]:
        text.append(name + "\n```lean\n" + source(key, name).strip() + "\n```")
    return "\n\n".join(text) + "\n"
