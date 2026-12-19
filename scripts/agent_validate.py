"""Validate published Agent Pilot records without executing candidate code."""
import argparse
from datetime import datetime
import math
from pathlib import Path
import re
import sys

if __package__:
    from . import agent_grade, agent_runner
else:
    import agent_grade
    import agent_runner

ROOT = agent_runner.ROOT
RUN_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def valid_score(score, maximum):
    return score is None or (type(score) in (int, float) and math.isfinite(score) and 0 <= score <= maximum)


def equal_score(a, b):
    if a is None or b is None:
        return a is b
    return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)


def validate_grade(run, report, manifest, data, work):
    require(report.get("schema_version") == 1 and report.get("official") is False,
            "expected pilot grade schema")
    require(report.get("benchmark_family") == "agent" and report.get("suite_version") == manifest["suite_version"]
            and report.get("source_benchmark_commit") == manifest["source_benchmark_commit"]
            and report.get("run_id") == data["run_id"], "grade source mismatch")
    spec=agent_grade.load_json(ROOT/"benchmarks/agent/v0.1.0/grading.json")
    require(report.get("grader_version") == spec["grader_version"], "grader version mismatch")
    require(report.get("evaluation_type") == "independent" and report.get("review_status") == "required",
            "expected independent preliminary evaluation")
    require(report.get("result_sha256") == agent_grade.sha256(run / "result.json") and
            report.get("answers_sha256") == agent_grade.sha256(run / "answers.json"), "grade input hash mismatch")
    require(isinstance(report.get("docker_image"), str) and re.fullmatch(r"sha256:[0-9a-f]{64}", report["docker_image"]),
            "missing grading image")
    require(not data.get("docker_image") or data["docker_image"] == report["docker_image"],
            "public test and grader image mismatch")
    grades = report.get("cases")
    require(isinstance(grades, list) and len(grades) == len(work), "grade case count mismatch")
    totals = []
    all_three = True
    for grade, (case, records) in zip(grades, work):
        require(grade["case_id"] == case["case_id"] and grade["max_score"] == case["max_score"], "grade case mismatch")
        rows = grade["repetitions"]
        require(isinstance(rows, list) and len(rows) == case["repeat"], "grade repetition count mismatch")
        known = {r["number"]:r for r,_ in records}
        scores = []
        for number, row in enumerate(rows, 1):
            require(type(row.get("number")) is int and row["number"] == number, "invalid grade repetition")
            status = known.get(number, {}).get("status", "not_graded")
            require(row["trial_status"] == status, "trial status mismatch")
            score = row.get("score")
            require(valid_score(score, case["max_score"]), "invalid score")
            if status in agent_grade.UNAVAILABLE or status == "not_graded":
                require(score is None, "unavailable trial cannot have a score")
            if (data["orchestrator"] == "independent" and number in known
                    and known[number].get("selected_candidate") is None
                    and status not in agent_grade.UNAVAILABLE):
                require(score == 0, "unselected candidate must score zero")
            scores.append(score)
        expected = sum(scores)/len(scores) if all(v is not None for v in scores) else None
        require(valid_score(grade.get("score"), case["max_score"]) and equal_score(grade.get("score"), expected),
                "case score aggregate mismatch")
        totals.append(expected)
        all_three = all_three and len(rows) == 3
    complete = all_three and len(work) == len(manifest["cases"]) and all(v is not None for v in totals)
    total = sum(totals) if complete else None
    require(valid_score(report.get("total"),100) and equal_score(report.get("total"), total), "total mismatch")


def validate_public(run):
    manifest = agent_runner.load_manifest()
    require(run.is_dir() and not run.is_symlink() and RUN_ID.fullmatch(run.name), "invalid run folder")
    require(all(p.is_file() and not p.is_symlink() for p in run.iterdir()), "unexpected file type")
    data, work = agent_grade.validate_run(run, manifest)
    require(bool(work), "empty run")
    answers = agent_grade.load_json(run/"answers.json")
    for case, _ in work:
        require(not any(r["status"] == "running" and str(r["number"]) in answers.get(case["case_id"], {})
                        for r in case["repetitions"]), "unfinalized answer cannot be published")
    report = agent_grade.load_json(run/"grade.json")
    validate_grade(run, report, manifest, data, work)
    pub = agent_grade.load_json(run/"publication.json")
    require(pub.get("run_id") == run.name and pub.get("local_run_id") == data["run_id"]
            and pub.get("reviewed") is True, "publication review missing")
    timestamp = datetime.fromisoformat(pub["reviewed_at"])
    require(timestamp.utcoffset() is not None, "review timestamp requires a time zone")
    allowed = {"result.json","answers.json","grade.json","publication.json"}
    for case, records in work:
        for row,_ in records:
            allowed.add(f"{case['case_id']}-{row['number']}.json")
    require({p.name for p in run.iterdir()} == allowed, "unexpected or missing publication file")
    return data, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        for version in (ROOT/"results/agent").glob("v*"):
            require(version.name == "v" + agent_runner.VERSION and version.is_dir() and not version.is_symlink(), "unsupported agent version")
            for run in version.iterdir():
                validate_public(run)
        print("Agent Pilot validation passed")
    except (ValueError, TypeError, KeyError, OSError):
        print("Agent Pilot validation failed", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
