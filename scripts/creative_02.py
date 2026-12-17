"""Prepare creative-02 locally and inspect submissions without running them."""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import struct

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "benchmarks/v0.2.0"
CASE = next(c for c in json.loads((SUITE / "manifest.json").read_text("utf8"))["agent_cases"]
            if c["id"] == "creative-02")
VIEWS = ("front", "side", "back", "q45", "q225")


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", value):
        raise ValueError("invalid ID")
    return value


def reference(path):
    data = path.read_bytes()
    blob = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
    if blob != CASE["reference_git_blob"]:
        raise ValueError("reference.jpg differs from the pinned original")
    return data


def prepare(source, name, destination):
    name = identifier(name)
    data = reference(source)
    question = (SUITE / CASE["prompt"]).read_text("utf8")
    destination.mkdir(parents=True, exist_ok=False)
    (destination / "reference.jpg").write_bytes(data)
    (destination / "TASK.md").write_text(f"ID = {name}\n\n" + question, encoding="utf8")


def required(folder, name):
    path = folder / name
    if path.resolve().parent != folder.resolve() or path.is_symlink() or not path.is_file() or not path.stat().st_size:
        raise ValueError(f"missing or invalid file: {name}")
    return path


def inspect(folder):
    reference(required(folder, "reference.jpg"))
    d = json.loads(required(folder, "run.json").read_text("utf-8-sig"))
    if not isinstance(d, dict):
        raise ValueError("invalid run.json")
    name = identifier(d.get("id"))
    if not required(folder, "TASK.md").read_text("utf8").startswith(f"ID = {name}\n"):
        raise ValueError("unexpected ID")
    for key in ("model", "agent", "effort", "blender", "started_at", "finished_at"):
        if not isinstance(d.get(key), str) or (key != "effort" and not d[key].strip()):
            raise ValueError(f"missing {key}")
    if not re.match(r"^(?:Blender )?(?:[5-9]|[1-9][0-9]+)\.[0-9]+", d["blender"]):
        raise ValueError("Blender 5+ required")
    first, last = [datetime.fromisoformat(d[k].replace("Z", "+00:00"))
                   for k in ("started_at", "finished_at")]
    if not first.tzinfo or not last.tzinfo or last <= first:
        raise ValueError("invalid timing")
    n, best = d.get("rounds"), d.get("adopted_round")
    if type(n) is not int or type(best) is not int or not 1 <= best <= n:
        raise ValueError("invalid rounds")
    for suffix in ("build.py", "character.blend", "report.md"):
        required(folder, f"{name}_{suffix}")
    for i in range(n + 1):
        directory = folder if not i else folder / "rounds" / f"{i:02d}"
        if not directory.resolve().is_relative_to(folder.resolve()):
            raise ValueError("external directory")
        for view in VIEWS:
            path = required(directory, f"{name}_{view}.png")
            with path.open("rb") as image:
                header = image.read(24)
            if header != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + struct.pack(">II",1024,1024):
                raise ValueError(f"invalid PNG header or dimensions: {path.name}")
    return dict(benchmark_version="0.2.0", case_id=CASE["id"], metadata=d,
                reported_elapsed_seconds=(last-first).total_seconds(),
                checked_png_headers=5*(n+1), score=None, evaluation_type=None,
                status="needs_review")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    start = actions.add_parser("prepare")
    start.add_argument("reference", type=Path, nargs="?", default=SUITE / CASE["reference_path"])
    start.add_argument("id")
    check = actions.add_parser("check")
    check.add_argument("folder", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "prepare":
            dest = ROOT / "local-runs" / "creative-02" / identifier(args.id)
            prepare(args.reference, args.id, dest)
            print(dest)
        else:
            print(json.dumps(inspect(args.folder), indent=2))
    except (ValueError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
