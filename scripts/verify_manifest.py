import hashlib
from pathlib import Path


def main():
    root = Path(__file__).resolve().parent.parent
    manifest = root / "MANIFEST.sha256"
    checked = 0
    bad = []
    for line in manifest.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        expected, name = line.split("  ", 1)
        path = root / name
        if not path.is_file():
            bad.append((name, "missing"))
            continue
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        checked += 1
        if actual != expected:
            bad.append((name, "hash mismatch"))
    for name, reason in bad:
        print(f"{reason}: {name}")
    print(f"checked={checked} bad={len(bad)}")
    raise SystemExit(1 if bad else 0)


if __name__ == "__main__":
    main()
