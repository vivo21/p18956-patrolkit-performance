"""Collect raw sampling lines and pytest summaries for final evidence."""

import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
FILES = [
    ("baseline", "patrolkit-baseline.txt"),
    ("solution-ref", "patrolkit-solution.txt"),
    ("alt-ref", "patrolkit-alt.txt"),
    ("evade-1", "patrolkit-evade-1.txt"),
    ("evade-2", "patrolkit-evade-2.txt"),
    ("evade-3", "patrolkit-evade-3.txt"),
    ("rename-ref", "patrolkit-rename.txt"),
]


def main():
    output = []
    for label, filename in FILES:
        path = ROOT / "evidence" / filename
        output.append(f"=== {label} ({filename}) ===")
        if not path.is_file():
            output.append("missing raw output")
            output.append("")
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        summaries = [
            line.strip()
            for line in text.splitlines()
            if re.search(r"=+\s+\d+ (?:failed|passed).*(?:passed|failed)", line)
        ]
        if summaries:
            output.append("summary: " + summaries[-1])
        samples = [
            line.strip()
            for line in text.splitlines()
            if "[sampling]" in line
        ]
        if samples:
            output.extend(samples)
        else:
            output.append("no [sampling] lines (assertion stopped before sampling)")
        output.append("")
    target = ROOT / "evidence" / "sampling.txt"
    target.write_text("\n".join(output) + "\n", encoding="utf-8", newline="\n")
    print(target.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
