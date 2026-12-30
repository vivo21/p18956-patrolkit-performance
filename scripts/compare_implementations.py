"""Compare list/API and dashboard values from two implementation measurements.

Both inputs are produced by scripts/measure_patrol.py against the same synthetic
seed and the same query parameters. The comparison is explicit evidence for the
bid's "two implementations produce identical list and dashboard values" claim.
"""

import argparse
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def _digest(value):
    return hashlib.sha256(
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode(
            "utf-8"
        )
    ).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--solution",
        default=str(ROOT / "evidence" / "measure-reference.json"),
    )
    parser.add_argument(
        "--alt", default=str(ROOT / "evidence" / "measure-alt-ref.json")
    )
    parser.add_argument(
        "--out", default=str(ROOT / "evidence" / "equivalence.txt")
    )
    args = parser.parse_args()
    solution = json.loads(Path(args.solution).read_text(encoding="utf-8"))
    alt = json.loads(Path(args.alt).read_text(encoding="utf-8"))
    sol_list = solution.get("list_api", {}).get("body", {})
    alt_list = alt.get("list_api", {}).get("body", {})
    sol_dash = solution.get("dashboard", {}).get("body", {})
    alt_dash = alt.get("dashboard", {}).get("body", {})
    checks = [
        ("list_api.count", sol_list.get("count"), alt_list.get("count")),
        ("list_api.results", sol_list.get("results"), alt_list.get("results")),
        (
            "list_api.next_cursor",
            sol_list.get("next_cursor"),
            alt_list.get("next_cursor"),
        ),
        ("dashboard.start", sol_dash.get("start"), alt_dash.get("start")),
        ("dashboard.end", sol_dash.get("end"), alt_dash.get("end")),
        ("dashboard.site", sol_dash.get("site"), alt_dash.get("site")),
        ("dashboard.metrics", sol_dash.get("metrics"), alt_dash.get("metrics")),
        ("dashboard.rows", sol_dash.get("rows"), alt_dash.get("rows")),
    ]
    lines = [
        "Two-implementation equivalence check",
        f"solution={Path(args.solution).as_posix()}",
        f"alt={Path(args.alt).as_posix()}",
        f"solution_branch={solution.get('branch')}",
        f"alt_branch={alt.get('branch')}",
        "",
        "query parameters:",
        "  list_api: " + json.dumps(solution.get("list_api", {}).get("params"), ensure_ascii=False),
        "  dashboard: " + json.dumps(
            {
                "start": sol_dash.get("start"),
                "end": sol_dash.get("end"),
                "site": sol_dash.get("site"),
            },
            ensure_ascii=False,
        ),
        "",
    ]
    ok = True
    for name, left, right in checks:
        equal = left == right
        ok = ok and equal
        lines.append(f"{name}: equal={equal}")
        lines.append(f"  solution_sha256={_digest(left)}")
        lines.append(f"  alt_sha256={_digest(right)}")
        if name in ("list_api.count", "list_api.next_cursor"):
            lines.append(f"  solution={left!r}")
            lines.append(f"  alt={right!r}")
    lines.append("")
    lines.append("list_api first result (solution): " + json.dumps(
        (sol_list.get("results") or [None])[0], ensure_ascii=False
    ))
    lines.append("dashboard metrics: " + json.dumps(
        sol_dash.get("metrics"), ensure_ascii=False
    ))
    lines.append("dashboard rows count: " + str(len(sol_dash.get("rows") or [])))
    lines.append("")
    lines.append("difference_zero=" + str(ok))
    text = "\n".join(lines) + "\n"
    Path(args.out).write_text(text, encoding="utf-8", newline="\n")
    print(text)
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
