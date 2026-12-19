"""Build Agent pilot JSON data without touching the existing Model Benchmark site."""
from collections import Counter
import json
import math
from pathlib import Path
import shutil
from statistics import median

if __package__:
    from . import agent_validate, agent_grade, agent_runner
else:
    import agent_validate
    import agent_grade
    import agent_runner

ROOT = agent_runner.ROOT


def measured_median(rows, key):
    values = [r.get(key) for r in rows]
    if not values or not all(type(v) in (int,float) and math.isfinite(v) and v >= 0 for v in values):
        return None
    return median(values)


def build(root=ROOT):
    out = root/"dist/agent"
    entries = []
    # Validate all records before replacing generated runs. No candidate code is run.
    for version in sorted((root/"results/agent").glob("v*")):
        if version.name != "v" + agent_runner.VERSION or not version.is_dir() or version.is_symlink():
            raise ValueError("unsupported agent results version")
        for source in sorted(version.iterdir()):
            data, grade = agent_validate.validate_public(source)
            answers = agent_grade.load_json(source/"answers.json")
            detail = dict(result=data, grade=grade, answers=answers)
            rows = [r for c in data["cases"] for r in c["repetitions"]]
            statuses = Counter(r["status"] for r in rows)
            planned = sum(c["repeat"] for c in data["cases"])
            complete_records = len(rows) == planned
            path = f"runs/{version.name}/{source.name}/detail.json"
            summary = dict(id=source.name, suite_version=data["suite_version"], profile=data["profile"],
                           orchestrator=data["orchestrator"], harness_version=data.get("harness_version"),
                           model=data.get("model"), models=data.get("models"), roles=data.get("roles"),
                           measured_at=data.get("measured_at"),
                           official=False, score=grade["total"], statuses=dict(statuses),
                           planned_trials=planned,
                           recorded_trials=len(rows), completed_trials=statuses.get("completed",0),
                           median_elapsed_seconds=measured_median(rows,"elapsed_seconds") if complete_records else None,
                           median_input_tokens=measured_median(rows,"input_tokens") if complete_records else None,
                           median_output_tokens=measured_median(rows,"output_tokens") if complete_records else None,
                           detail=path)
            # Fail on non-standard JSON instead of leaking invalid data to the viewer.
            json.dumps(detail, ensure_ascii=False, allow_nan=False)
            json.dumps(summary, ensure_ascii=False, allow_nan=False)
            entries.append((summary,detail))
    out.mkdir(parents=True,exist_ok=True)
    generated = out/"runs"
    if generated.exists():
        shutil.rmtree(generated)
    for summary,detail in entries:
        target = out/summary["detail"]
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(json.dumps(detail,ensure_ascii=False,allow_nan=False),encoding="utf8")
    (out/"data.json").write_text(json.dumps(dict(schema_version=1,benchmark_family="agent",
                   official=False, runs=[s for s,_ in entries]),ensure_ascii=False,allow_nan=False),encoding="utf8")


if __name__=="__main__":
    build()
