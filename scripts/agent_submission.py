"""Stage an explicitly reviewed Agent Pilot result; never push or publish."""
import argparse
from datetime import datetime
from pathlib import Path
import shutil
import sys

if __package__:
    from . import agent_grade, agent_runner, agent_validate
else:
    import agent_grade
    import agent_runner
    import agent_validate

ROOT = agent_runner.ROOT


def stage(source, grade_path, run_id):
    if not agent_validate.RUN_ID.fullmatch(run_id):
        raise ValueError("invalid run ID")
    for path in (source/"result.json", source/"answers.json", grade_path):
        if not path.is_file() or path.is_symlink():
            raise ValueError("publication input must be a regular file")
    manifest = agent_runner.load_manifest()
    data, work = agent_grade.validate_run(source, manifest)
    report = agent_grade.load_json(grade_path)
    agent_validate.validate_grade(source, report, manifest, data, work)
    target = ROOT / "results/agent" / ("v" + manifest["suite_version"]) / run_id
    target.mkdir(parents=True, exist_ok=False)
    try:
        for name in ("result.json","answers.json"):
            shutil.copyfile(source/name, target/name)
        shutil.copyfile(grade_path,target/"grade.json")
        for case, records in work:
            for row,_ in records:
                name = f"{case['case_id']}-{row['number']}.json"
                if (source/name).is_symlink():
                    raise ValueError("checkpoint cannot be a symlink")
                shutil.copyfile(source/name,target/name)
        agent_runner.atomic_json(target/"publication.json",dict(run_id=run_id, local_run_id=data["run_id"],
                                 reviewed=True, reviewed_at=datetime.now().astimezone().isoformat(timespec="seconds")))
        agent_validate.validate_public(target)
    except BaseException:
        shutil.rmtree(target)
        raise
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("--grade",type=Path,required=True)
    parser.add_argument("--run-id",required=True)
    parser.add_argument("--reviewed",action="store_true",required=True,
                        help="Confirm independent review and removal of secrets before staging")
    args = parser.parse_args()
    try:
        print(stage(args.source,args.grade,args.run_id))
    except (ValueError, TypeError, KeyError, OSError):
        parser.error("invalid or duplicate Agent Pilot result; no publication performed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
