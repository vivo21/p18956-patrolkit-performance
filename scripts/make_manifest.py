import hashlib
import subprocess
from pathlib import Path


def main():
    root = Path(__file__).resolve().parent.parent
    listed = subprocess.check_output(
        ["git", "ls-files", "-z"], cwd=root
    ).decode("utf-8").split("\0")
    names = sorted(
        name
        for name in listed
        if name and name != "MANIFEST.sha256"
    )
    lines = []
    for name in names:
        data = (root / name).read_bytes()
        lines.append(f"{hashlib.sha256(data).hexdigest()}  {name}")
    (root / "MANIFEST.sha256").write_text(
        "\n".join(lines) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"wrote MANIFEST.sha256 with {len(lines)} entries")


if __name__ == "__main__":
    main()
