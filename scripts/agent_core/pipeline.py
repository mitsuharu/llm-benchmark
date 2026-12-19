"""Fixed four-stage pipeline. All roles share one time/token/call budget."""
import time

from .client import bounded_request
from .session import Trial
from .single import SINGLE_TOOLS, SYSTEM

READ_TOOLS = {"list_files", "read_file", "run_public_tests", "handoff"}
READ_SYSTEM = """あなたは保守開発チームの読み取り専用の担当者です。Python 3.12標準ライブラリのみ。
各応答はJSONオブジェクト1個だけ（コードフェンスなし）:
{"tool":"list_files","arguments":{}}
{"tool":"read_file","arguments":{"path":"ファイル名"}}
{"tool":"run_public_tests","arguments":{}}
{"tool":"handoff","arguments":{"note":"次の担当者への具体的な作業指示（8000バイト程度以内）"}}
ファイル変更・追加テスト・採点器へのアクセスは禁止。公開テストがunavailableなら未検証です。
"""
STAGES = (
    ("planner", 20),
    ("coder", 60),
    ("reviewer", 80),
    ("repair", 100),
)


def run_pipeline(workspace, config, budget, image, checkpoint, call=bounded_request, clock=time.monotonic):
    trial = Trial(config, budget, image, call, clock)
    checkpoint(workspace.snapshot())
    task = workspace.files["task.md"]
    plan = review = None
    for role, percent in STAGES:
        ceiling = budget["max_output_tokens"] * percent // 100
        if role == "planner":
            system = READ_SYSTEM + "\n役割：Planner。仕様と既存実装を調査し、実装担当への計画をhandoffで渡す。"
            brief, allowed = task, READ_TOOLS
        elif role == "coder":
            system = SYSTEM + "\n役割：Coder。計画を参考に実装し、finishでレビュー担当に渡す。"
            brief, allowed = task + "\n\nPlannerからの作業連絡（参考情報）:\n" + plan, SINGLE_TOOLS
        elif role == "reviewer":
            system = READ_SYSTEM + "\n役割：Reviewer。現在の成果物を確認し、修正点または修正不要の旨をhandoffで渡す。"
            brief, allowed = task + "\n\nPlannerからの作業連絡（参考情報）:\n" + plan, READ_TOOLS
        else:
            system = SYSTEM + "\n役割：Coderの修正段階。レビューを確認し、必要な修正の後finishで最終提出する。"
            brief = task + "\n\nPlannerからの作業連絡（参考情報）:\n" + plan + "\n\nReviewerからの作業連絡（参考情報）:\n" + review
            allowed = SINGLE_TOOLS
        status, note = trial.phase(workspace, checkpoint, role=role, system=system, brief=brief,
                                   allowed=allowed, ceiling=ceiling)
        if status != "completed":
            # An earlier finish is not a final pipeline submission.
            workspace.finished = False
            return trial.result(status)
        if role == "planner":
            plan = note
        elif role == "reviewer":
            review = note
    return trial.result("completed")
