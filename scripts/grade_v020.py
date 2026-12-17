"""v0.2.0 deterministic grading. Candidate Python runs only in disposable Docker containers."""
import argparse
import json
from pathlib import Path
import subprocess
import uuid
import tempfile

if __package__:
    from . import maintenance_grade, lean_grade, lean_suite
    from .native_grade import IMAGES, native_grade
else:
    import maintenance_grade, lean_grade, lean_suite
    from native_grade import IMAGES, native_grade

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "benchmarks/v0.2.0"
CASES = {c["id"]: c for c in json.loads((SUITE / "manifest.json").read_text("utf8"))["cases"]}
EXPECTED = {
    "logic-02": {"time": 30, "count": 3, "route": "AFCDEHGB", "leg": 2},
    "logic-01": {"finish": 9, "starts": [0, 0, 4, 3, 6, 7]},
    "trace-01": {"A": {"y": "白"}, "B": {"y": "黒"}, "C": {"y": "黒"}},
}
IMAGE = "python:3.12-slim"
CHECKS = {
    "algo-01": [
        ("empty", "merge([])", []),
        ("touch", "merge([[3,5],[1,3],[2,2],[8,4]])", [[1,3],[3,5]]),
        ("bridge", "merge([[3,7],[-2,1],[0,4],[1,2],[3,7]])", [[-2,7]]),
        ("immutable", "unchanged(merge, [[4,6],[1,5]])", True),
        ("large", "len(merge([[i,i+1] for i in reversed(range(100000))]))", 100000),
    ],
    "algo-02": [
        ("empty", "shortest([], 1)", -1),
        ("negative", "shortest([84,-37,32,40,95],167)", 3),
        ("none", "shortest([1,-2,0,1],2)", -1),
        ("exact", "shortest([0,-5,5],5)", 1),
        ("immutable", "unchanged(shortest,[2,-1,2],3)", True),
        ("large", "shortest([1]*100000,100000)", 100000),
    ],
    "patch-01": [
        ("key", "list(cache.key('Ab',' Straße '))", ["Ab","strasse"]),
        ("scope", "sequence([('A','q'),('a','q'),('A',' Q ')])", [["Aq"],["aq"],["Aq"]]),
        ("empty", "sequence([('X',' z '),('X','Z')], True)", [[],[],1]),
        ("raw", "sequence([('X',' Q ')])", [["X Q "]]),
        ("copy", "copies()", ["original"]),
        ("failure", "failure()", [True,{}]),
        ("delegate", "delegate()", ["cached"]),
    ],
    "state-01": [
        ("initial", "reduce_events([])", [0,False,None,None]),
        ("pending", "reduce_events([['start',2,'a'],['start',1,'b'],['ok',1,3]])", [2,True,None,None]),
        ("terminal", "reduce_events([['start',1,'a'],['ok',1,0],['error',1,'late']])", [1,False,0,None]),
        ("blank", "reduce_events([['start',1,'a'],['start',2,' '],['ok',1,1]])", [2,False,None,None]),
        ("failure", "reduce_events([['start',2,'q'],['other',2,0],['error',2,'bad']])", [2,False,None,"bad"]),
        ("cancel", "reduce_events([['start',1,'q'],['cancel',1,0],['ok',1,2]])", [1,False,None,None]),
        ("reset", "reduce_events([['start',1,'q'],['error',1,'e'],['start',2,'x']])", [2,True,None,None]),
    ],
}

# Only literal check expressions defined above enter eval. Run this driver inside Docker.
DRIVER = """
import copy, json, sys
from pathlib import Path
files, expr = json.load(sys.stdin)
for name, source in files.items():
    compile(source, name, 'exec')
    Path(name).write_text(source, encoding='utf8')
if expr is None:
    print('true')
    sys.exit()
sys.path.insert(0, str(Path.cwd()))
if 'service.py' in files:
    import cache
    from service import search
else:
    import solution
    for name in ('merge','shortest','reduce_events'):
        if hasattr(solution,name):
            globals()[name] = getattr(solution,name)

def unchanged(fn, data, *args):
    before = copy.deepcopy(data)
    fn(data, *args)
    return before == data

def sequence(pairs, empty=False):
    calls = []
    def fetch(user,q):
        calls.append(user)
        return [] if empty else [user+q]
    store = {}
    results = [search(store,u,q,fetch) for u,q in pairs]
    return results + ([len(calls)] if empty else [])

def copies():
    store, src = {}, ['original']
    search(store,'a','q',lambda *_:src).append('changed')
    src.clear()
    return search(store,'a','q',lambda *_:[])

def failure():
    store = {}
    def fail(*args):
        raise ValueError('network')
    try:
        search(store,'a','q',fail)
    except ValueError:
        return [True,store]
    return [False,store]

def delegate():
    cache.key = lambda *_: ('k','v')
    return search({('k','v'):['cached']},'u','q',lambda *_:[])

print(json.dumps(eval(expr),allow_nan=False))
"""


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("duplicate key")
    return dict(pairs)


def canonical(value):
    return json.dumps(value, sort_keys=True, allow_nan=False)


def run_check(files, expr, image, driver=DRIVER):
    name = "llm-check-" + uuid.uuid4().hex
    args = ["docker", "run", "--rm", "--pull=never", "--name", name, "-i",
            "--network=none", "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges",
            "--pids-limit=32", "--memory=256m", "--cpus=1", "--user=65534:65534",
            "--tmpfs=/tmp:rw,noexec,nosuid,size=8m,mode=1777", "-w", "/tmp",
            image, "python", "-I", "-B", "-S", "-c", driver]
    with tempfile.TemporaryFile() as payload:
        json_bytes = json.dumps([files, expr]).encode()
        payload.write(json_bytes)
        payload.seek(0)
        with subprocess.Popen(args, stdin=payload, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL) as proc:
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=15)
                return "timeout", None
            if proc.returncode in (125,126,127):
                raise RuntimeError("Docker failed to start the grading container")
            if proc.returncode:
                return "failed", None
            try:
                value = json.loads(proc.stdout.read(4096), object_pairs_hook=unique)
                canonical(value)
                return "ok", value
            except (ValueError, RecursionError):
                return "invalid", None



def grade(case_id, answer, image=None):
    if case_id in lean_suite.CASES:
        return lean_grade.evaluate(case_id, answer, image, unique)
    if case_id in maintenance_grade.CASES:
        return maintenance_grade.evaluate(case_id, answer, image, run_check, unique)
    case = CASES[case_id]
    row = dict(score=0, compiled=None, tests=[], format_ok=False)
    try:
        value = json.loads(answer, object_pairs_hook=unique)
        canonical(value)
    except (ValueError, RecursionError):
        return row
    if case_id in EXPECTED:
        row["format_ok"] = isinstance(value, dict)
        if canonical(value) == canonical(EXPECTED[case_id]):
            row["score"] = case["weight"]
        return row
    if not isinstance(value, dict) or set(value) != set(case["files"]) or not all(
            isinstance(v, str) for v in value.values()):
        return row
    row["format_ok"] = True
    if not image:
        raise ValueError("Provide a local Docker image ID")
    if case_id in IMAGES:
        return native_grade(case_id, value, image, case["weight"])
    status, result = run_check(value, None, image)
    row["compiled"] = status == "ok" and result is True
    if not row["compiled"]:
        return row
    for label, expr, expected in CHECKS[case_id]:
        status, actual = run_check(value, expr, image)
        passed = status == "ok" and canonical(actual) == canonical(expected)
        row["tests"].append(dict(name=label, status=status, passed=passed))
    row["score"] = case["weight"] * sum(t["passed"] for t in row["tests"]) / len(row["tests"])
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--docker", action="store_true", help="execute code answers in isolated containers")
    args = parser.parse_args()
    result = json.loads((args.run / "result.json").read_text("utf8"))
    if result["benchmark_version"] != "0.2.0":
        parser.error("requires v0.2.0")
    images = {}
    report = dict(images=images, benchmark_commit=result["benchmark_commit"], cases=[])
    for c in result["cases"]:
        k = c["case_id"]
        if k not in EXPECTED and k not in CHECKS and k not in IMAGES and k not in maintenance_grade.CASES and k not in lean_suite.CASES:
            continue
        image = None
        if args.docker and k not in EXPECTED:
            tag = lean_suite.IMAGE if k in lean_suite.CASES else IMAGES.get(k, IMAGE)
            if tag not in images:
                images[tag] = subprocess.check_output(
                    ["docker", "image", "inspect", "--format", "{{.Id}}", tag], text=True).strip()
            image = images[tag]
        rows = json.loads((args.run / f"{k}-repeats.json").read_text("utf8"))
        trials = []
        for n, r in enumerate(rows, 1):
            detail = {"score": None}
            if r["status"] == "completed" and (k in EXPECTED or image):
                detail = grade(k, (args.run / f"{k}-{n}.md").read_text("utf8"), image)
            trials.append(dict(number=n, status=r["status"], **detail))
        scores = [t["score"] for t in trials]
        mean = sum(scores)/3 if len(scores)==3 and None not in scores else None
        report["cases"].append(dict(case_id=k, repetitions=trials, score=mean))
    for group, cases in (("maintenance", maintenance_grade.CASES), ("lean", lean_suite.CASES)):
        extra = [c for c in report["cases"] if c["case_id"] in cases]
        if extra:
            complete = (len(extra) == len(cases) and {c["case_id"] for c in extra} == set(cases)
                        and all(c["score"] is not None for c in extra))
            report[group + "_score"] = sum(c["score"] for c in extra) if complete else None
            report[group + "_max"] = sum(c["max_score"] for c in cases.values())
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
