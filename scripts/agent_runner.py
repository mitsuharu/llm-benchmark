"""Experimental Agent benchmark pilot. Existing model runner is unchanged."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import subprocess
import sys
import uuid

if __package__:
    from .agent_core.model_config import validate_team_config, public_configuration, connection_for_role, ROLES
    from .agent_core.single import run_trial
    from .agent_core.pipeline import run_pipeline
    from .agent_core.independent import run_independent
    from .agent_core.workspace import Workspace
    from .hardware import detect
else:
    from agent_core.model_config import validate_team_config, public_configuration, connection_for_role, ROLES
    from agent_core.single import run_trial
    from agent_core.pipeline import run_pipeline
    from agent_core.independent import run_independent
    from agent_core.workspace import Workspace
    from hardware import detect

ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.1.0"
HARNESS_VERSION = "0.1.4"


def atomic_json(path, value):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    tmp.replace(path)


def load_manifest():
    path = ROOT / "benchmarks" / "agent" / ("v" + VERSION) / "manifest.json"
    return json.loads(path.read_text("utf8"))


def get_image(tag):
    if tag is None:
        return None
    try:
        image = subprocess.check_output(["docker", "image", "inspect", "--format", "{{.Id}}", tag],
                                        stderr=subprocess.DEVNULL, text=True, timeout=10).strip()
    except (OSError, subprocess.SubprocessError):
        raise ValueError("Docker image unavailable; prepare python:3.12-slim first") from None
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", image):
        raise ValueError("invalid Docker image ID")
    return image


def git_commit():
    try:
        return subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"],
                                       stderr=subprocess.DEVNULL, text=True, timeout=5).strip()
    except (OSError, subprocess.SubprocessError):
        return None


def run(args, config, image):
    manifest = load_manifest()
    cases = [c for c in manifest["cases"] if not args.case or args.case == c["id"]]
    if not cases:
        raise ValueError("unknown case")
    budget = manifest["profiles"][args.profile]
    orchestrator = getattr(args, "orchestrator", "single")
    if budget.get("require_usage") and any(not connection_for_role(config, role)[1].get("include_usage", True) for role in ROLES[orchestrator]):
        raise ValueError("profile requires API token usage on all participating models")
    execute = {"single": run_trial, "pipeline": run_pipeline, "independent": run_independent}[orchestrator]
    source = ROOT / "benchmarks" / ("v" + manifest["source_benchmark_version"])
    # Verify every selected input before any model requests.
    for case in cases:
        Workspace(source / case["source_folder"], case)
    run_id = uuid.uuid4().hex
    out = ROOT / "local-runs" / "agent" / run_id
    out.mkdir(parents=True)
    result = dict(schema_version=1, benchmark_family="agent", suite_version=VERSION,
                  benchmark_commit=git_commit(), source_benchmark_version=manifest["source_benchmark_version"],
                  source_benchmark_commit=manifest["source_benchmark_commit"],
                  runner_version=HARNESS_VERSION, harness_version=HARNESS_VERSION, run_id=run_id,
                  profile=args.profile, official=False, orchestrator=orchestrator,
                  measured_at=datetime.now().astimezone().isoformat(timespec="seconds"),
                  **public_configuration(config, orchestrator),
                  environment=detect(), environment_scope="runner_host", budget=budget,
                  docker_image=image, cases=[], total=None)
    atomic_json(out / "result.json", result)
    answers = {}
    for case in cases:
        row = dict(case_id=case["id"], max_score=case["max_score"], repeat=args.repeat,
                   repetitions=[], score=None)
        result["cases"].append(row)
        answers[case["id"]] = {}
        for number in range(1, args.repeat + 1):
            row["repetitions"].append(dict(number=number, status="running", score=None))
            atomic_json(out / "result.json", result)
            workspace = Workspace(source / case["source_folder"], case)
            artifact = out / f"{case['id']}-{number}.json"

            def checkpoint(files):
                atomic_json(artifact, files)

            # A checkpoint exists even if interrupted, but is not a completed trial.
            if orchestrator == "independent":
                candidates_dir = out / "candidates" / case["id"] / str(number)
                candidates_dir.mkdir(parents=True)

                def candidate_checkpoint(candidate_id, files):
                    atomic_json(candidates_dir / (candidate_id + ".json"), files)

                trial = execute(workspace, config, budget, image, checkpoint, candidate_checkpoint=candidate_checkpoint)
            else:
                trial = execute(workspace, config, budget, image, checkpoint)
            row["repetitions"][-1] = dict(number=number, **trial)
            answers[case["id"]][str(number)] = json.dumps(workspace.snapshot(), ensure_ascii=False)
            atomic_json(out / "answers.json", answers)
            atomic_json(out / "result.json", result)
    print(out)
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("doctor", "run"):
        p = sub.add_parser(action)
        p.add_argument("--config", type=Path, required=True)
        p.add_argument("--docker", action="store_true", help="enable public tests, using preloaded python:3.12-slim")
        if action == "run":
            p.add_argument("--version", required=True, choices=[VERSION])
            p.add_argument("--profile", choices=list(load_manifest()["profiles"]), default="pilot")
            p.add_argument("--orchestrator", choices=["single", "pipeline", "independent"], default="single")
            p.add_argument("--case")
            p.add_argument("--repeat", type=int, default=3)
    args = parser.parse_args()
    try:
        config = validate_team_config(json.loads(args.config.read_text("utf8")))
        image = get_image("python:3.12-slim" if args.docker else None)
        if args.action == "doctor":
            print(json.dumps({"configuration_valid": True, "docker_image": image,
                              "environment": detect(), "api_connectivity_checked": False},
                             ensure_ascii=False, indent=2))
            return 0
        if args.repeat < 1:
            raise ValueError("repeat must be positive")
        return run(args, config, image)
    except (ValueError, OSError, TypeError, KeyError) as exc:
        # Configuration may contain private paths; avoid printing arbitrary error details.
        if isinstance(exc, ValueError) and not isinstance(exc, json.JSONDecodeError):
            parser.error(str(exc))
        parser.error("invalid configuration or local file unavailable")


if __name__ == "__main__":
    sys.exit(main())
