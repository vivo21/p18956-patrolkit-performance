"""Regenerate static evidence for branches, candidate isolation and wheelhouse."""

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
CANDIDATE = Path(
    os.environ.get("PATROLKIT_CANDIDATE_REPO", ROOT.parent / "p18956-patrolkit-candidate")
)
BRANCHES = [
    "review-p18956",
    "solution-ref",
    "alt-ref",
    "evade-1",
    "evade-2",
    "evade-3",
    "rename-ref",
]
VERIFIER_TESTS = [
    "test_list.py",
    "test_plans.py",
    "test_pagination.py",
    "test_stats.py",
    "test_export.py",
    "test_regression.py",
]
CANDIDATE_ALLOWED_SCRIPTS = {
    "scripts/build_wheelhouse.py",
    "scripts/refresh_summary_cron.example",
}


def git(*args, cwd=ROOT):
    result = subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        check=True,
    )
    return result.stdout


def tracked(ref, cwd=ROOT):
    return git("ls-tree", "-r", "--name-only", ref, cwd=cwd).decode("utf-8").splitlines()


def content(ref, path):
    return git("show", f"{ref}:{path}")


def sha256_bytes(value):
    return hashlib.sha256(value).hexdigest()


def source_files(paths):
    return sorted(
        path
        for path in paths
        if path.split("/", 1)[0] in {"patrol", "patrolkit"}
    )


def main():
    if not (CANDIDATE / ".git").exists():
        raise SystemExit(f"candidate repository not found: {CANDIDATE}")
    candidate_head = git("rev-parse", "HEAD", cwd=CANDIDATE).decode().strip()
    candidate_files = tracked("HEAD", cwd=CANDIDATE)
    candidate_tree = set(candidate_files)
    baseline_files = tracked(BRANCHES[0])
    baseline_sources = source_files(baseline_files)
    baseline_verifier = sorted(
        path for path in baseline_files if path.startswith("verifier/")
    )
    lines = ["Static checks"]
    lines.append(
        "baseline patrolkit+patrol source files (review-p18956 @ {}): {}".format(
            git("rev-parse", BRANCHES[0]).decode().strip(), len(baseline_sources)
        )
    )
    for branch in ("solution-ref", "alt-ref"):
        lines.append(
            f"{branch} source files: {len(source_files(tracked(branch)))}"
        )
    lines.append(f"verifier files: {len(baseline_verifier)}")
    counts = {}
    for name in VERIFIER_TESTS:
        text = content(BRANCHES[0], f"verifier/{name}").decode("utf-8")
        counts[name] = len(re.findall(r"^\s*def test_", text, flags=re.MULTILINE))
    lines.append(
        "verifier test counts: "
        + json.dumps(counts, ensure_ascii=False)
        + " total="
        + str(sum(counts.values()))
    )
    lines.append("branches:")
    for branch in BRANCHES:
        lines.append(f"  {branch} {git('rev-parse', branch).decode().strip()}")
    lines.append(f"candidate main: {candidate_head}")
    lines.append(f"candidate tracked files: {len(candidate_files)}")
    verifier_matches = all(
        (CANDIDATE / path).is_file()
        and sha256_bytes(content(BRANCHES[0], path)) == sha256_bytes((CANDIDATE / path).read_bytes())
        for path in baseline_verifier
    )
    lines.append(f"candidate verifier sha256 matches baseline: {verifier_matches}")
    baseline_source_matches = all(
        (CANDIDATE / path).is_file()
        and sha256_bytes(content(BRANCHES[0], path)) == sha256_bytes((CANDIDATE / path).read_bytes())
        for path in baseline_sources
    )
    lines.append(
        f"candidate initial source sha256 matches baseline: {baseline_source_matches}"
    )
    forbidden = []
    for path in candidate_files:
        if path.startswith(("solution/", "alt/", "evidence/")):
            forbidden.append(path)
        elif path in {"EVIDENCE.md", "SELF-CHECK.md", "MANIFEST.sha256", "trajectory.md"}:
            forbidden.append(path)
        elif path.startswith("scripts/") and path not in CANDIDATE_ALLOWED_SCRIPTS:
            forbidden.append(path)
    lines.append(
        "candidate forbidden paths (solution/alt/evidence/EVIDENCE/SELF-CHECK/MANIFEST/trajectory/other scripts): "
        + json.dumps(sorted(forbidden), ensure_ascii=False)
    )
    review_wheels = sorted((ROOT / "wheelhouse").glob("*.whl"))
    candidate_wheels = sorted((CANDIDATE / "wheelhouse").glob("*.whl"))
    parts = []
    for path in review_wheels:
        other = CANDIDATE / "wheelhouse" / path.name
        parts.append(other.is_file() and path.read_bytes() == other.read_bytes())
    wheel_matches = bool(review_wheels) and len(review_wheels) == len(candidate_wheels) and all(parts)
    lines.append(f"wheelhouse wheels: {len(review_wheels)} (candidate {len(candidate_wheels)})")
    lines.append(f"candidate wheelhouse bytes match review: {wheel_matches}")
    sums = {}
    for root in (ROOT, CANDIDATE):
        entries = {}
        for line in (root / "wheelhouse" / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
            if line.strip():
                digest, name = line.split("  ", 1)
                entries[name] = digest
        actual = {
            path.name: sha256_bytes(path.read_bytes())
            for path in sorted((root / "wheelhouse").glob("*.whl"))
        }
        sums[root.name] = entries == actual and len(entries) == 18
    lines.append(
        "wheelhouse SHA256SUMS matches all wheels: "
        + json.dumps(sums, ensure_ascii=False)
    )
    (ROOT / "evidence" / "static-checks.txt").write_text(
        "\n".join(lines) + "\n", encoding="utf-8", newline="\n"
    )
    verifier_lines = []
    for path in baseline_verifier:
        relative = path.removeprefix("verifier/")
        candidate_bytes = (CANDIDATE / path).read_bytes()
        baseline_bytes = content(BRANCHES[0], path)
        verifier_lines.append(
            "{}  candidate={}  baseline={}  match={}".format(
                relative,
                sha256_bytes(candidate_bytes),
                sha256_bytes(baseline_bytes),
                candidate_bytes == baseline_bytes,
            )
        )
    (ROOT / "evidence" / "candidate-verifier-hash.txt").write_text(
        "\n".join(verifier_lines) + "\n", encoding="utf-8", newline="\n"
    )
    (ROOT / "evidence" / "candidate-ls-files.txt").write_text(
        "\n".join(candidate_files) + "\n", encoding="utf-8", newline="\n"
    )
    print("\n".join(lines))


if __name__ == "__main__":
    main()
