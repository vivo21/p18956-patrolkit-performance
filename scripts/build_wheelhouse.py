"""Rebuild the offline wheelhouse for CPython 3.13 on selected platforms.

This script needs network access and a Python with pip. It is a build helper,
not part of the verifier; the delivered wheelhouse already exists and the run
scripts install from it with --no-index.
"""

import argparse
import hashlib
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--platform",
        action="append",
        default=None,
        help="pip platform tag; may be repeated (default: win_amd64 and manylinux2014_x86_64)",
    )
    parser.add_argument("--python-version", default="3.13")
    parser.add_argument("--implementation", default="cp")
    parser.add_argument("--abi", default="cp313")
    args = parser.parse_args()
    platforms = args.platform or ["win_amd64", "manylinux2014_x86_64"]
    destination = ROOT / "wheelhouse"
    destination.mkdir(parents=True, exist_ok=True)
    requirements = ROOT / "requirements.txt"
    for platform in platforms:
        command = [
            sys.executable,
            "-m",
            "pip",
            "download",
            "--disable-pip-version-check",
            "--only-binary=:all:",
            "--dest",
            str(destination),
            "--platform",
            platform,
            "--python-version",
            args.python_version,
            "--implementation",
            args.implementation,
            "--abi",
            args.abi,
            "-r",
            str(requirements),
        ]
        print("RUN", " ".join(command), flush=True)
        subprocess.run(command, check=True)
    wheels = sorted(destination.glob("*.whl"))
    lines = [
        f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}"
        for path in wheels
    ]
    (destination / "SHA256SUMS.txt").write_text(
        "\n".join(lines) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"wrote {destination / 'SHA256SUMS.txt'} with {len(lines)} entries")


if __name__ == "__main__":
    main()
