"""In-memory, exact-name workspace; candidate code is never executed on the host."""
import hashlib
import json
import re
import subprocess
import uuid

MAX_FILE = 64 * 1024
MAX_TOTAL = 256 * 1024

DRIVER = """
import json, sys, unittest
from pathlib import Path
files = json.load(sys.stdin)
for name, text in files.items():
    Path(name).write_text(text, encoding="utf8")
sys.path.insert(0, "/tmp")
suite = unittest.defaultTestLoader.loadTestsFromName("test_legacy")
result = unittest.TextTestRunner().run(suite)
sys.exit(0 if result.wasSuccessful() and result.testsRun > 0 and not result.skipped else 1)
"""


def digest(text):
    return hashlib.sha256(text.encode("utf8")).hexdigest()


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def parse_action(text):
    action = json.loads(text, object_pairs_hook=unique)
    if not isinstance(action, dict) or set(action) != {"tool", "arguments"}:
        raise ValueError("expected tool and arguments")
    if not isinstance(action["tool"], str) or not isinstance(action["arguments"], dict):
        raise ValueError("invalid action")
    return action


def public_tests(files, image, timeout):
    if not image or not re.fullmatch(r"sha256:[0-9a-f]{64}", image):
        return {"status": "unavailable"}
    if timeout <= 0:
        return {"status": "timeout"}
    name = "agent-public-" + uuid.uuid4().hex
    args = ["docker", "run", "--rm", "--pull=never", "--name", name, "-i",
            "--network=none", "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges",
            "--pids-limit=32", "--memory=256m", "--cpus=1", "--user=65534:65534",
            "--tmpfs=/tmp:rw,noexec,nosuid,size=8m,mode=1777", "-w", "/tmp", image,
            "python", "-I", "-B", "-S", "-c", DRIVER]
    try:
        proc = subprocess.run(args, input=json.dumps(files).encode(), stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=min(10, timeout))
        return {"status": "infrastructure_error" if proc.returncode in (125, 126, 127)
                else "passed" if proc.returncode == 0 else "failed"}
    except subprocess.TimeoutExpired:
        try:
            cleanup = subprocess.run(["docker", "rm", "-f", name], stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, timeout=5)
            if cleanup.returncode:
                return {"status": "cleanup_error"}
        except (OSError, subprocess.TimeoutExpired):
            return {"status": "cleanup_error"}
        return {"status": "timeout"}
    except OSError:
        return {"status": "infrastructure_error"}


class Workspace:
    def __init__(self, source, case):
        self.editable = tuple(case["files"])
        if len(set(self.editable)) != len(self.editable) or any(
            not re.fullmatch(r"[a-z_]+\.py", n) or n.startswith("test_") for n in self.editable
        ):
            raise ValueError("invalid manifest file names")
        self.files = {}
        for name in ("task.md", "test_legacy.py", *self.editable):
            data = (source / name).read_bytes().replace(b"\r\n", b"\n")
            if hashlib.sha256(data).hexdigest() != case["sha256"][name]:
                raise ValueError("source hash mismatch: " + name)
            self.files[name] = data.decode("utf8")
        self.finished = False

    def snapshot(self):
        return {key: self.files[key] for key in self.editable}

    def execute(self, action, image, remaining, tester=public_tests):
        tool, args = action["tool"], action["arguments"]
        if tool == "list_files" and not args:
            return {"files": list(self.files)}
        if tool == "read_file" and set(args) == {"path"}:
            path = args["path"]
            if isinstance(path, str) and path in self.files:
                return {"content": self.files[path], "sha256": digest(self.files[path])}
        if tool == "write_file" and set(args) == {"path", "content", "expected_sha256"}:
            path, content = args["path"], args["content"]
            if isinstance(path, str) and path in self.editable and isinstance(content, str):
                try:
                    size = len(content.encode("utf8"))
                except UnicodeError:
                    return {"error": "invalid text"}
                if size > MAX_FILE or sum(len(x.encode("utf8")) for k, x in self.snapshot().items() if k != path) + size > MAX_TOTAL:
                    return {"error": "file size limit"}
                if args["expected_sha256"] != digest(self.files[path]):
                    return {"error": "conflict"}
                self.files[path] = content
                return {"sha256": digest(content)}
        if tool == "run_public_tests" and not args:
            return tester({**self.snapshot(), "test_legacy.py": self.files["test_legacy.py"]}, image, remaining)
        if tool == "finish" and not args:
            self.finished = True
            return {"status": "finished"}
        return {"error": "invalid operation"}
