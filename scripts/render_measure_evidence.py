"""Render measurement JSON files as human-readable EXPLAIN/sampling reports."""

import argparse
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def _section(name, data, out):
    out.append(f"=== {name} ===")
    out.append(
        "status={status} queries={queries} median_ms={median_ms} "
        "samples_ms={samples_ms} n={n} warmup={warmup} "
        "cache_cleared_before_each={cache_cleared} offset_in_sql={offset}".format(
            status=data.get("status"),
            queries=data.get("queries"),
            median_ms=data.get("median_ms"),
            samples_ms=data.get("samples_ms"),
            n=data.get("n"),
            warmup=data.get("warmup"),
            cache_cleared=data.get("cache_cleared_before_each"),
            offset=data.get("offset_in_sql"),
        )
    )
    if "query_counts" in data:
        out.append("query_counts=" + json.dumps(data.get("query_counts")))
    if "count" in data:
        out.append(
            "count={count} result_ids={ids}".format(
                count=data.get("count"), ids=data.get("result_ids")
            )
        )
    if "touches_workorder" in data:
        out.append("touches_workorder=" + str(data.get("touches_workorder")))
    if data.get("rows_sql"):
        out.append("SQL: " + data["rows_sql"])
    if data.get("sql"):
        for index, sql in enumerate(data["sql"]):
            out.append(f"SQL[{index}]: {sql}")
    if data.get("plan"):
        out.append("EXPLAIN (ANALYZE, BUFFERS):")
        out.append(data["plan"])
    for index, plan in enumerate(data.get("plans") or []):
        out.append(f"EXPLAIN (ANALYZE, BUFFERS) [{index}]:")
        out.append(plan)
    out.append("")


def render(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    out = [
        "mode={} branch={} database={} python={} django={}".format(
            data.get("mode"),
            data.get("branch"),
            data.get("database"),
            data.get("python"),
            data.get("django"),
        ),
    ]
    sampling = data.get("sampling") or {}
    out.append(
        "sampling: n={n} warmup={warmup} timing={timing} memory={memory} "
        "cache={cache} database={database}".format(
            n=sampling.get("samples"),
            warmup=sampling.get("warmup"),
            timing=sampling.get("timing"),
            memory=sampling.get("memory"),
            cache=sampling.get("cache"),
            database=sampling.get("database"),
        )
    )
    out.append("")
    for name in ("list", "list_api", "pending", "deep", "dashboard"):
        if isinstance(data.get(name), dict):
            _section(name, data[name], out)
    export = data.get("export") or {}
    out.append("=== export ===")
    for key in (
        "expected_rows",
        "samples",
        "warmup",
        "memory_samples_mib",
        "memory_max_mib",
        "memory_rows",
        "memory_streaming",
        "time_samples_s",
        "time_median_s",
        "time_rows",
        "time_streaming",
    ):
        out.append(f"{key}={json.dumps(export.get(key), ensure_ascii=False)}")
    out.append("")
    return "\n".join(out)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--input", default=str(ROOT / "evidence" / "measure-baseline.json")
    )
    parser.add_argument(
        "--output", default=str(ROOT / "evidence" / "explain-baseline.txt")
    )
    args = parser.parse_args()
    text = render(args.input)
    Path(args.output).write_text(text, encoding="utf-8", newline="\n")
    print("wrote", args.output, "chars", len(text))


if __name__ == "__main__":
    main()
