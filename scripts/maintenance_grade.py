"""Opt-in maintenance grading. Candidate files never run on the host."""
import ast
import json

if __package__:
    from .maintenance import CASES, ROOT
else:
    from maintenance import CASES, ROOT

DRIVER = """
import json, sys, unittest, io
from pathlib import Path
files, case = json.load(sys.stdin)
for name, source in files.items():
    compile(source, name, "exec")
    Path(name).write_text(source, encoding="utf8")
if case is None:
    print("true")
    sys.exit()
sys.path.insert(0, "/tmp")
suite = unittest.defaultTestLoader.loadTestsFromName(case)
result = unittest.TextTestRunner(stream=io.StringIO()).run(suite)
print(json.dumps(result.wasSuccessful() and result.testsRun == 1 and not result.skipped))
"""


def suites(key):
    folder = ROOT / CASES[key]["folder"]
    return {"test_legacy": (folder / "test_legacy.py").read_text("utf8"),
            "test_regression": (ROOT.parents[1] / "tests/maintenance" / (key + ".py")).read_text("utf8")}


def checks(key):
    for module, source in suites(key).items():
        for cls in ast.parse(source).body:
            if isinstance(cls, ast.ClassDef):
                for method in cls.body:
                    if isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef)) and method.name.startswith("test_"):
                        yield f"{module}.{cls.name}.{method.name}"


def evaluate(key, answer, image, execute, unique):
    case = CASES[key]
    row = dict(score=0, format_ok=False, compiled=None, tests=[], legacy_passed=None)
    try:
        files = json.loads(answer, object_pairs_hook=unique)
    except (ValueError, RecursionError):
        return row
    if (not isinstance(files, dict) or set(files) != set(case["files"])
            or not all(isinstance(src, str) for src in files.values())):
        return row
    if not image:
        raise ValueError("Docker image required")
    row["format_ok"] = True
    files.update({name + ".py": src for name, src in suites(key).items()})
    status, value = execute(files, None, image, driver=DRIVER)
    row["compiled"] = status == "ok" and value is True
    if not row["compiled"]:
        return row
    for name in checks(key):
        status, value = execute(files, name, image, driver=DRIVER)
        row["tests"].append(dict(name=name, status=status, passed=status == "ok" and value is True))
    legacy = [t["passed"] for t in row["tests"] if t["name"].startswith("test_legacy.")]
    extra = [t["passed"] for t in row["tests"] if t["name"].startswith("test_regression.")]
    if not legacy or not extra:
        raise RuntimeError("missing tests")
    row["legacy_passed"] = all(legacy)
    if row["legacy_passed"]:
        row["score"] = case["max_score"] * sum(extra) / len(extra)
    return row
