"""Small CLI pilot, separate from API benchmarks. Retain only final answers."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import uuid

if __package__:
    from . import maintenance, lean_suite, knowledge
else:
    import maintenance, lean_suite, knowledge

ROOT = Path(__file__).resolve().parents[1]
QUESTIONS = ROOT / "benchmarks/v0.2.0/questions"
CASES = ("logic-01", "trace-01", "logic-02")
RULE = "問題文だけに基づき解答する。外部ツール、検索、ファイル参照は禁止。解答だけを返す。\n"


def command(client, model):
    binary = shutil.which(client)
    if not binary:
        raise SystemExit(f"{client} not installed")
    if client == "claude":
        return [binary, "-p", "--model", model, "--tools", "", "--disable-slash-commands",
                "--strict-mcp-config", "--no-session-persistence", "--output-format", "json"]
    return [binary, "exec", "--ignore-user-config", "--ephemeral", "--skip-git-repo-check",
            "--sandbox", "read-only", "-m", model, "-c", 'model_reasoning_effort="medium"', "--json", "-"]


def extract(client, output):
    if client == "claude":
        event = json.loads(output)
        if event.get("is_error") or event.get("subtype") != "success":
            raise ValueError("Claude error")
        return event["result"]
    events = [json.loads(line) for line in output.splitlines()]
    items = [e["item"] for e in events if e["type"] in ("item.started", "item.completed")]
    if any(i["type"] not in ("agent_message", "reasoning") for i in items):
        raise ValueError("tool activity")
    answers = [e["item"]["text"] for e in events if e["type"] == "item.completed"
               and e["item"]["type"] == "agent_message"]
    if not answers or not any(e["type"] == "turn.completed" for e in events):
        raise ValueError("missing answer")
    return answers[-1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("client", choices=("codex", "claude"))
    parser.add_argument("model")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--case", choices=(*CASES, *maintenance.CASES, *lean_suite.CASES, *knowledge.CASES))
    selection.add_argument("--maintenance", action="store_true")
    selection.add_argument("--lean", action="store_true")
    selection.add_argument("--knowledge", action="store_true")
    args = parser.parse_args()
    cases = (args.case,) if args.case else CASES
    if args.maintenance:
        cases = tuple(maintenance.CASES)
    if args.lean:
        cases = tuple(lean_suite.CASES)
    if args.knowledge:
        cases = tuple(knowledge.CASES)
    cmd = command(args.client, args.model)
    out = ROOT / "local-runs" / uuid.uuid4().hex
    out.mkdir(parents=True)
    print(out, flush=True)
    result = dict(benchmark_version="0.2.0", model=args.model, runtime=args.client,
                  benchmark_commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
                  runtime_version=subprocess.check_output([cmd[0],"--version"], text=True).strip(),
                  pilot=True, cases=[{"case_id": k} for k in cases])
    (out/"result.json").write_text(json.dumps(result,indent=2),encoding="utf8")
    for case in cases:
        prompt = RULE + (knowledge.prompt(case) if case in knowledge.CASES else
                         lean_suite.prompt(case) if case in lean_suite.CASES else
                         maintenance.prompt(case) if case in maintenance.CASES else
                         (QUESTIONS / f"{case}.md").read_text("utf8"))
        rows = []
        for n in range(1,4):
            answer = ""
            with tempfile.TemporaryDirectory() as cwd:
                start = time.monotonic()
                try:
                    r = subprocess.run(cmd, cwd=cwd, input=prompt.encode(), capture_output=True,
                                       timeout=300, check=True)
                    answer = extract(args.client, r.stdout)
                    status = "completed" if answer else "error"
                except subprocess.TimeoutExpired:
                    status = "timeout"
                except (ValueError, KeyError, subprocess.CalledProcessError):
                    status = "error"
                elapsed = time.monotonic() - start
            rows.append(dict(status=status,elapsed_seconds=elapsed))
            (out/f"{case}-{n}.md").write_text(answer,encoding="utf8")
            (out/f"{case}-repeats.json").write_text(json.dumps(rows,indent=2),encoding="utf8")
            if status == "error":
                raise SystemExit("CLI failed or used tools. Check login and model.")


if __name__ == "__main__":
    main()
