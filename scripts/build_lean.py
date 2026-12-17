"""Download the official x86_64 toolchain. Docker verifies its digest before unpacking."""
from pathlib import Path
import subprocess
import tempfile

from lean_suite import IMAGE

URL = "https://github.com/leanprover/lean4/releases/download/v4.19.0/lean-4.19.0-linux.tar.zst"


def main():
    dockerfile = Path(__file__).parent / "lean/Dockerfile"
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["curl", "-fsSL", "--retry", "3", "-o", str(Path(tmp)/"lean.tar.zst"), URL],
                       check=True)
        subprocess.run(["docker", "build", "-t", IMAGE, "-f", str(dockerfile), tmp], check=True)


if __name__ == "__main__":
    main()
