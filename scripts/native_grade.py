"""Build and run fixed probes. Never pass candidate filenames or commands to the shell."""
import io
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile
import uuid

DIR = Path(__file__).with_name("native")
IMAGES = {"swift-03": "swift:6.0.3", "ts-01": "llm-benchmark-ts:5.8.3"}
PROBES = {
    "swift-03": ("Probe.swift", ["TokenBook.swift", "SearchCache.swift"],
                 "swiftc -swift-version 6 -strict-concurrency=complete -parse-as-library "
                 "-module-cache-path /tmp/modules TokenBook.swift SearchCache.swift Probe.swift -o probe",
                 "./probe", ["tokens", "latest", "invalidate", "failed-refresh", "other-key", "restart"]),
    "ts-01": ("probe.ts", ["model.ts", "sync.ts"],
              "tsc --strict --noUncheckedIndexedAccess --exactOptionalPropertyTypes "
              "--target ES2022 --module commonjs --noEmitOnError model.ts sync.ts probe.ts",
              "node probe.js", ["winner", "collision", "delete", "ties", "replay", "copy", "order", "large"]),
}


def native_grade(case_id, files, image, weight):
    probe, names, build, run, labels = PROBES[case_id]
    if set(files) != set(names):
        raise ValueError("unexpected source files")
    name = "llm-native-" + uuid.uuid4().hex
    command = (
        "tar xf - || exit 125\n"
        f"timeout 60 {build} >/dev/null 2>&1 || exit $?\n"
        "echo compiled\n"
        f"timeout 10 {run} > /tmp/result 2>/dev/null || exit $?\n"
        "head -c 1024 /tmp/result"
    )
    args = ["docker", "run", "--rm", "--pull=never", "--name", name, "-i", "--network=none",
            "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges", "--pids-limit=96",
            "--cpus=2", "--memory=2g", "--user=65534:65534", "--env=HOME=/tmp",
            "--tmpfs=/tmp:rw,exec,nosuid,size=256m,mode=1777", "-w", "/tmp", image,
            "sh", "-c", command]
    with tempfile.TemporaryFile() as payload:
        with tarfile.open(fileobj=payload, mode="w") as bundle:
            for filename in names + [probe]:
                data = (DIR / probe).read_bytes() if filename == probe else files[filename].encode()
                info = tarfile.TarInfo(filename)
                info.size = len(data)
                bundle.addfile(info, io.BytesIO(data))
        payload.seek(0)
        try:
            result = subprocess.run(args, stdin=payload, capture_output=True, timeout=85)
        except subprocess.TimeoutExpired:
            subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=15)
            raise RuntimeError("Docker deadline exceeded")
    if result.returncode in (125,126,127,137):
        raise RuntimeError("Check container resources and toolchain")
    compiled = result.stdout.startswith(b"compiled\n")
    status = "ok" if not result.returncode else "timeout" if result.returncode == 124 else "failed"
    try:
        checks = json.loads(result.stdout.partition(b"\n")[2]) if compiled and status == "ok" else []
    except (ValueError, RecursionError):
        checks = []
    if not isinstance(checks, list) or len(checks) != len(labels) or not all(type(x) is bool for x in checks):
        checks = [False] * len(labels)
        if status == "ok":
            status = "invalid"
    tests = [dict(name=k, status=status, passed=v) for k,v in zip(labels, checks)]
    return dict(format_ok=True, compiled=compiled, tests=tests, score=weight*sum(checks)/len(labels))
