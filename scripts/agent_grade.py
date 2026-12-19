"""独立採点者向け。Pilotの記録を上書きせず、固定Docker採点器の結果を別途保存する。"""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sys
import uuid

if __package__:
    from . import agent_runner, grade_v020
    from .agent_core.workspace import Workspace, MAX_FILE, MAX_TOTAL, unique
    from .agent_core.model_config import ROLES, PUBLIC_FIELDS, IDENTIFIER
else:
    import agent_runner
    import grade_v020
    from agent_core.workspace import Workspace, MAX_FILE, MAX_TOTAL, unique
    from agent_core.model_config import ROLES, PUBLIC_FIELDS, IDENTIFIER


ROOT = agent_runner.ROOT
UNAVAILABLE = {"running", "not_run", "infrastructure_error", "api_error", "usage_unavailable"}
STATUS = UNAVAILABLE | {"completed", "truncated", "timeout", "budget_limit", "budget_overrun",
                        "no_candidate", "response_limit", "request_limit", "input_budget_overrun"}


def load_json(path):
    return json.loads(path.read_text("utf8"), object_pairs_hook=unique)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_grader(manifest):
    spec = load_json(ROOT / "benchmarks/agent/v0.1.0/grading.json")
    if spec["source_commit"] != manifest["source_benchmark_commit"]:
        raise ValueError("grader source mismatch")
    for path, expected in spec["sha256"].items():
        if hashlib.sha256((ROOT / path).read_bytes().replace(b"\r\n", b"\n")).hexdigest() != expected:
            raise ValueError("grader hash mismatch")
    for case in manifest["cases"]:
        Workspace(ROOT / "benchmarks/v0.2.0" / case["source_folder"], case)
    return spec


def validate_run(run, manifest):
    data = load_json(run / "result.json")
    answers = load_json(run / "answers.json") if (run / "answers.json").exists() else {}
    for key in ("suite_version", "benchmark_family", "source_benchmark_version", "source_benchmark_commit"):
        if data.get(key) != manifest[key]:
            raise ValueError("run version or source mismatch")
    if data.get("schema_version") != 1 or data.get("official") is not False:
        raise ValueError("expected pilot schema 1")
    profile = data.get("profile")
    if profile not in manifest["profiles"] or data.get("budget") != manifest["profiles"][profile]:
        raise ValueError("run profile or budget mismatch")
    if data.get("orchestrator") not in ("single", "pipeline", "independent"):
        raise ValueError("unknown orchestrator")
    if "models" in data:
        models, roles = data["models"], data.get("roles")
        if (not isinstance(models, dict) or not models or not isinstance(roles,dict)
                or set(roles) != set(ROLES[data["orchestrator"]])
                or any(not isinstance(v,str) or v not in models for v in roles.values())
                or set(models) != set(roles.values())):
            raise ValueError("model assignment mismatch")
        for key, meta in models.items():
            if (not IDENTIFIER.fullmatch(key) or not isinstance(meta,dict)
                    or set(meta) != set(PUBLIC_FIELDS) | {"include_usage"}):
                raise ValueError("invalid public model metadata")
        expected_model = next(iter(models.values())) if len(models)==1 else None
        if data.get("model") != expected_model:
            raise ValueError("model summary mismatch")
    else:
        roles = None
    definitions = {c["id"]: c for c in manifest["cases"]}
    seen = set()
    work = []
    if not isinstance(data.get("cases"), list) or not isinstance(answers, dict):
        raise ValueError("invalid cases or answers")
    for case in data["cases"]:
        case_id = case["case_id"]
        if case_id not in definitions or case_id in seen or case["max_score"] != definitions[case_id]["max_score"]:
            raise ValueError("case or weight mismatch")
        seen.add(case_id)
        repeat = case.get("repeat")
        if type(repeat) is not int or repeat < 1:
            raise ValueError("invalid repeat")
        rows = case["repetitions"]
        if not isinstance(rows, list) or len(rows) > repeat:
            raise ValueError("invalid repetitions")
        by_number = answers.get(case_id, {})
        if not isinstance(by_number, dict):
            raise ValueError("invalid case answers")
        expected = set()
        records = []
        for i, row in enumerate(rows, 1):
            if type(row.get("number")) is not int or row["number"] != i or row.get("status") not in STATUS:
                raise ValueError("invalid trial number or status")
            status = row["status"]
            if roles is not None:
                for field in ("events","phases"):
                    for event in row.get(field, []):
                        if event.get("role") not in roles or roles[event["role"]] != event.get("model_key"):
                            raise ValueError("recorded role model mismatch")
            if status in ("running", "not_run"):
                # Interrupted between writing answers and finalizing result.json is ungraded.
                continue
            key = str(i)
            expected.add(key)
            answer = by_number.get(key)
            if not isinstance(answer, str) or len(answer.encode("utf8")) > MAX_TOTAL * 6 + 4096:
                raise ValueError("missing or oversized answer")
            files = json.loads(answer, object_pairs_hook=unique)
            checkpoint = load_json(run / f"{case_id}-{i}.json")
            if (not isinstance(files, dict) or set(files) != set(definitions[case_id]["files"])
                    or not all(isinstance(v,str) and len(v.encode("utf8")) <= MAX_FILE for v in files.values())
                    or sum(len(v.encode("utf8")) for v in files.values()) > MAX_TOTAL or files != checkpoint):
                raise ValueError("candidate checkpoint mismatch")
            records.append((row, answer))
        # Running trial may have final answer written immediately before final result update.
        running = {str(r["number"]) for r in rows if r["status"] == "running"}
        if set(by_number) - expected - running:
            raise ValueError("orphan answers")
        work.append((case, records))
    if set(answers) - seen:
        raise ValueError("orphan case answers")
    return data, work


def evaluate(run, image, grader=grade_v020.grade):
    manifest = agent_runner.load_manifest()
    spec = verify_grader(manifest)
    result_hash = sha256(run / "result.json")
    answers_hash = sha256(run / "answers.json") if (run / "answers.json").exists() else None
    data, work = validate_run(run, manifest)
    if data.get("docker_image") and data["docker_image"] != image:
        raise ValueError("grading image differs from public test image")
    cases = []
    for case, records in work:
        rows = []
        for row, answer in records:
            status = row["status"]
            if status in UNAVAILABLE:
                graded = dict(score=None, reason="infrastructure unavailable")
            elif data["orchestrator"] == "independent" and row.get("selected_candidate") is None:
                graded = dict(score=0, reason="no candidate selected")
            else:
                graded = grader(case["case_id"], answer, image)
                score = graded.get("score")
                if type(score) not in (int,float) or not 0 <= score <= case["max_score"]:
                    raise ValueError("invalid grader score")
            rows.append(dict(number=row["number"], trial_status=status, **graded))
        by_number = {r["number"]: r for r in rows}
        rows = [by_number.get(i, dict(number=i, trial_status="not_graded", score=None))
                for i in range(1, case["repeat"]+1)]
        scores = [r["score"] for r in rows]
        score = sum(scores)/len(scores) if all(v is not None for v in scores) else None
        cases.append(dict(case_id=case["case_id"], max_score=case["max_score"], score=score, repetitions=rows))
    # Only a complete 4-question x 3-trial run gets a suite score; still preliminary.
    complete = ({c["case_id"] for c in cases} == {c["id"] for c in manifest["cases"]}
                and all(len(c["repetitions"]) == 3 and c["score"] is not None for c in cases))
    if result_hash != sha256(run / "result.json") or answers_hash != (sha256(run / "answers.json") if (run / "answers.json").exists() else None):
        raise ValueError("run changed during evaluation")
    return dict(schema_version=1, benchmark_family="agent", suite_version=manifest["suite_version"],
                source_benchmark_commit=manifest["source_benchmark_commit"], grader_version=spec["grader_version"],
                run_id=data["run_id"], result_sha256=result_hash, answers_sha256=answers_hash,
                evaluated_at=datetime.now().astimezone().isoformat(timespec="seconds"),
                evaluation_type="independent", review_status="required", official=False, docker_image=image,
                cases=cases, total=sum(c["score"] for c in cases) if complete else None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--docker", action="store_true", required=True)
    args = parser.parse_args()
    try:
        image = agent_runner.get_image("python:3.12-slim")
        report = evaluate(args.run, image)
        path = args.run / ("grade-" + uuid.uuid4().hex + ".json")
        agent_runner.atomic_json(path, report)
        print(path)
    except (ValueError, KeyError, OSError, TypeError, RuntimeError):
        parser.error("grading unavailable or run validation failed; original measurement is unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
