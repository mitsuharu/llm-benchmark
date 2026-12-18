"""Check individual proof bodies in fresh containers. Never evaluate answers locally."""
import json
import re
import subprocess
import textwrap
import time
import uuid

if __package__:
    from .lean_suite import CASES, source
else:
    from lean_suite import CASES, source

BLOCK = re.compile(
    r'--|/-|-/|["#`«»]|\b(?:sorry|admit|axiom|axioms|sorryAx|unsafe|opaque|partial|'
    r'theorem|lemma|example|def|structure|inductive|instance|namespace|section|end|'
    r'import|prelude|macro|syntax|elab|initialize|attribute|set_option|run_tac|'
    r'run_elab|evalTactic|native_decide|implemented_by|extern|IO|Lean)\b'
)
ALLOWED = {"propext", "Classical.choice", "Quot.sound"}

DRIVER = """
import json, os, subprocess, sys, pathlib, resource
shared, target = json.load(sys.stdin)
resource.setrlimit(resource.RLIMIT_FSIZE, (4194304,4194304))
os.environ["LEAN_PATH"] = "/tmp"
def run(name, text, *args):
    pathlib.Path(name).write_text(text, encoding="utf8")
    with open("log", "wb") as log:
        code = subprocess.call(["lean","-j1",*args,name],stdout=log,stderr=subprocess.STDOUT)
    with open("log","rb") as log:
        return code, log.read(8192).decode("utf8","replace")
if shared:
    code, log = run("Shared.lean",shared,"-o","Shared.olean")
    if code:
        sys.exit(2)
print(json.dumps(run("Check.lean",target)))
"""


def run(image, shared, target, seconds=20):
    name = "llm-lean-" + uuid.uuid4().hex
    cmd = ["docker","run","--rm","--pull=never","--name",name,"-i","--network=none",
           "--read-only","--cap-drop=ALL","--security-opt=no-new-privileges","--pids-limit=48",
           "--memory=1g","--cpus=1","--user=65534:65534","--tmpfs=/tmp:rw,noexec,nosuid,size=32m,mode=1777",
           "-w","/tmp",image,"python","-I","-S","-c",DRIVER]
    try:
        proc = subprocess.run(cmd, input=json.dumps([shared,target]).encode(), capture_output=True,
                              timeout=seconds)
    except subprocess.TimeoutExpired:
        subprocess.run(["docker","rm","-f",name],capture_output=True,timeout=15)
        return -1, "timeout"
    if proc.returncode:
        raise RuntimeError(f"Lean environment failure ({proc.returncode}): {proc.stderr[:300]!r}")
    return json.loads(proc.stdout)


def audited(name, log):
    lines = [line for line in log.splitlines() if line.startswith(f"'{name}' ")]
    if len(lines) != 1 or "sorry" in log:
        return False
    if lines[0] == f"'{name}' does not depend on any axioms":
        return True
    match = re.fullmatch(rf"'{name}' depends on axioms: \[([^\]]+)\]", lines[0])
    return bool(match and set(match[1].split(", ")) <= ALLOWED)


def check(key, file, body, image):
    row = dict(name=file, passed=False, status="forbidden", elapsed_seconds=0)
    if not body.strip() or len(body) > 32768 or BLOCK.search(body) or any(
            not ch.isprintable() and ch not in "\n\r\t" for ch in body):
        return row
    template = source(key, file)
    name = re.search(r"theorem (\w+)", template)[1]
    proof = textwrap.indent(textwrap.dedent(body).strip("\r\n"), "  ")
    target = template.replace("  -- PROOF", proof) + f"\n#print axioms {name}\n"
    start = time.monotonic()
    code, log = run(image, source(key, "Shared.lean"), target)
    status = ("timeout" if code == -1 else "error" if code else
              "ok" if audited(name, log) else "audit_failed")
    row.update(status=status, passed=status == "ok", elapsed_seconds=round(time.monotonic()-start,3),
               diagnostic=log[:2000])
    return row


def evaluate(key, answer, image, unique):
    case = CASES[key]
    row = dict(score=0, format_ok=False, tests=[])
    try:
        files = json.loads(answer, object_pairs_hook=unique)
    except (ValueError, RecursionError):
        return row
    if not isinstance(files,dict) or set(files) != set(case["files"]) or not all(
            isinstance(body,str) for body in files.values()):
        return row
    if not image:
        raise ValueError("Lean Docker image required")
    row["format_ok"] = True
    row["tests"] = [check(key, f, files[f], image) for f in case["files"]]
    row["score"] = case["max_score"] * sum(t["passed"] for t in row["tests"]) / 2
    return row
