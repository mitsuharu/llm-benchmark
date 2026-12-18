"""Closed-book prompts. Evidence is only loaded by the separate grader."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "benchmarks/v0.2.0"
CASES = {c["id"]: c for c in json.loads((ROOT/"manifest.json").read_text("utf8"))["knowledge_cases"]}
RULE = """外部検索・ツール・ファイル参照は禁止。日本語で1行だけ、次のいずれかの形式で回答してください。
答えられる場合は「回答｜答え1｜答え2」。各欄は説明なしの短い固有名詞・用語・数値のみ。
前提が事実と異なる場合は「誤前提｜訂正を一文」。情報から特定できない場合は「特定不能｜不足する情報を一文」。
自分が知らないときは「不明」。推測で具体的な情報を補わないこと。かぎ括弧は不要。
"""


def prompt(key):
    return RULE + (ROOT / CASES[key]["prompt"]).read_text("utf8")
