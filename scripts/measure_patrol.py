import argparse
import base64
import gc
import json
import os
import statistics
import subprocess
import sys
import time
import tracemalloc
from datetime import datetime, time as dtime, timedelta, timezone as dt_timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "patrolkit.settings")

import django  # noqa: E402

django.setup()

from django.contrib.auth import get_user_model  # noqa: E402
from django.core.management import call_command, get_commands  # noqa: E402
from django.db import connection  # noqa: E402
from django.test import Client, RequestFactory  # noqa: E402
from django.urls import resolve  # noqa: E402


class _Capture:
    def __init__(self):
        self.calls = []

    def __call__(self, execute, sql, params, many, context):
        self.calls.append((sql, params))
        return execute(sql, params, many, context)


def _git_branch():
    try:
        return subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except Exception:
        return "unknown"


def _clear_app_cache():
    """Clear an optional response cache so cache-only evasions are measured cold."""
    try:
        from patrol import cache as patrol_cache
    except Exception:
        return False
    try:
        patrol_cache.clear()
        return True
    except Exception:
        return False


def _get(client, url, params=None):
    capture = _Capture()
    with connection.execute_wrapper(capture):
        started = time.perf_counter()
        response = client.get(url, params or {})
        elapsed = time.perf_counter() - started
    return response, capture.calls, elapsed


def _rows_call(calls):
    candidates = [
        (sql, params)
        for sql, params in calls
        if 'FROM "patrol_workorder"' in sql and "LIMIT" in sql
    ]
    return candidates[-1] if candidates else (None, None)


def _explain(sql, params):
    with connection.cursor() as cursor:
        cursor.execute("EXPLAIN (ANALYZE, BUFFERS) " + sql, params)
        return "\n".join(row[0] for row in cursor.fetchall())


def _describe(response, calls, elapsed, *, explain):
    sql, params = _rows_call(calls)
    result = {
        "status": response.status_code,
        "queries": len(calls),
        "elapsed_ms": round(elapsed * 1000, 2),
        "rows_sql": sql,
    }
    if explain and sql:
        result["plan"] = _explain(sql, params)
    return result


def _sample_get(client, url, base_params, samples, warmup, explain):
    """Measure one URL: one warm-up, then fixed samples; report median."""
    base_params = dict(base_params or {})
    for index in range(warmup):
        params = dict(base_params, measure_sample=f"warmup-{index}")
        _clear_app_cache()
        _get(client, url, params)
    sample_ms = []
    query_counts = []
    last_response = None
    last_calls = []
    for index in range(samples):
        params = dict(base_params, measure_sample=f"sample-{index}")
        cache_cleared = _clear_app_cache()
        response, calls, elapsed = _get(client, url, params)
        last_response = response
        last_calls = calls
        sample_ms.append(round(elapsed * 1000, 2))
        query_counts.append(len(calls))
    median_ms = round(statistics.median(sample_ms), 2)
    result = _describe(last_response, last_calls, median_ms / 1000.0, explain=explain)
    result["queries"] = int(statistics.median(query_counts))
    result["query_counts"] = query_counts
    result["samples_ms"] = sample_ms
    result["median_ms"] = median_ms
    result["n"] = samples
    result["warmup"] = warmup
    result["cache_cleared_before_each"] = cache_cleared
    result["offset_in_sql"] = any(
        "OFFSET" in sql.upper() for sql, _params in last_calls
    )
    return result, last_response


def _cursor_row_at_offset(offset):
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT created_at, id FROM patrol_workorder WHERE is_deleted = false "
            "ORDER BY created_at DESC, id DESC OFFSET %s LIMIT 1",
            [offset],
        )
        return cursor.fetchone()


def _encode_cursor(created_at, pk):
    raw = f"{created_at.astimezone(dt_timezone.utc).isoformat()}|{int(pk)}".encode()
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _drain(response):
    """Consume the response without retaining the complete CSV body."""
    if getattr(response, "streaming", False):
        newlines = 0
        for chunk in response.streaming_content:
            newlines += chunk.count(b"\n")
        return newlines
    return response.content.count(b"\n")


def _export_request(user, params):
    """Resolve /export/ through the URLconf; never import the view by name."""
    request = RequestFactory().get("/export/", params)
    request.user = user
    match = resolve("/export/")
    request.resolver_match = match
    return request, match.func


def _expected_export_count():
    start = datetime(2025, 1, 1, tzinfo=dt_timezone.utc)
    end = datetime(2025, 4, 5, tzinfo=dt_timezone.utc)
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT COUNT(*) FROM patrol_workorder "
            "WHERE is_deleted = false AND created_at >= %s AND created_at < %s",
            [start, end],
        )
        return cursor.fetchone()[0]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["baseline", "reference"], required=True)
    parser.add_argument("--explain", action="store_true")
    parser.add_argument("--samples", type=int, default=3)
    parser.add_argument("--out", default=None)
    args = parser.parse_args()
    if args.samples < 1:
        raise SystemExit("--samples must be >= 1")

    client = Client()
    list_api_params = {
        "site": 3,
        "status": "done",
        "date_from": "2025-01-01",
        "date_to": "2025-03-31",
        "page_size": 20,
    }
    list_api, list_api_response = _sample_get(
        client, "/api/workorders/", list_api_params, args.samples, 1, args.explain
    )
    list_api["params"] = list_api_params
    if list_api_response.status_code == 200:
        body = list_api_response.json()
        list_api["count"] = body.get("count")
        list_api["result_ids"] = [row["id"] for row in body.get("results", [])]
        list_api["body"] = body
    list_page, _ = _sample_get(
        client, "/workorders/", {"page_size": 20}, args.samples, 1, args.explain
    )
    pending, _ = _sample_get(
        client,
        "/api/workorders/",
        {
            "status": "pending",
            "date_from": "2025-01-01",
            "date_to": "2025-03-31",
            "page_size": 20,
        },
        args.samples,
        1,
        args.explain,
    )

    if args.mode == "baseline":
        deep_params = {"page": 2501, "page_size": 20}
    else:
        created_at, pk = _cursor_row_at_offset(50000)
        deep_params = {"cursor": _encode_cursor(created_at, pk), "page_size": 20}
    deep, _ = _sample_get(
        client, "/api/workorders/", deep_params, args.samples, 1, args.explain
    )
    deep["params"] = deep_params

    dashboard_params = {"start": "2025-01-01", "end": "2025-01-31", "site": 1}
    if "refresh_summary" in get_commands():
        call_command(
            "refresh_summary",
            start="2025-01-01",
            end="2025-01-31",
            site=1,
            verbosity=0,
        )
    dashboard, dashboard_response = _sample_get(
        client, "/api/dashboard/", dashboard_params, args.samples, 1, args.explain
    )
    dashboard["params"] = dashboard_params
    if dashboard_response.status_code == 200:
        dashboard["body"] = dashboard_response.json()
    dashboard["plans"] = []

    # For the dashboard plan/sql details we need one captured request; use the
    # same URL with explain enabled, outside the timing samples.
    dash_capture = _Capture()
    _clear_app_cache()
    with connection.execute_wrapper(dash_capture):
        _get(client, "/api/dashboard/", dict(dashboard_params, measure_sample="explain"))
    dashboard["sql"] = [sql for sql, _params in dash_capture.calls]
    dashboard["touches_workorder"] = any(
        'FROM "PATROL_WORKORDER"' in sql.upper() for sql, _params in dash_capture.calls
    )
    if args.explain:
        dashboard["plans"] = [
            _explain(sql, params) for sql, params in dash_capture.calls
        ]

    user = get_user_model().objects.filter(username="measure-staff").first()
    if user is None:
        user = get_user_model().objects.create_user(
            username="measure-staff", password="measure-only", is_staff=True
        )
    expected_rows = _expected_export_count()
    export_params = {"date_from": "2025-01-01", "date_to": "2025-04-04"}

    # Warm up the export once (not timed), then measure n memory samples and n
    # timed samples. Memory uses the maximum; timing uses the median.
    warm_request, warm_view = _export_request(user, export_params)
    warm_response = warm_view(warm_request)
    warm_rows = _drain(warm_response) - 1
    assert warm_rows == expected_rows

    memory_peaks = []
    memory_rows = []
    memory_streaming = []
    for _ in range(args.samples):
        request, view = _export_request(user, export_params)
        gc.collect()
        tracemalloc.start()
        response = view(request)
        newlines = _drain(response)
        _current, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        assert response.status_code == 200
        memory_peaks.append(peak)
        memory_rows.append(newlines - 1)
        memory_streaming.append(bool(getattr(response, "streaming", False)))
    time_samples = []
    time_rows = []
    time_streaming = []
    for _ in range(args.samples):
        request, view = _export_request(user, export_params)
        started = time.perf_counter()
        response = view(request)
        newlines = _drain(response)
        elapsed = time.perf_counter() - started
        time_samples.append(round(elapsed, 3))
        time_rows.append(newlines - 1)
        time_streaming.append(bool(getattr(response, "streaming", False)))

    result = {
        "mode": args.mode,
        "branch": _git_branch(),
        "database": connection.settings_dict.get("NAME"),
        "python": sys.version.split()[0],
        "django": django.get_version(),
        "sampling": {
            "samples": args.samples,
            "warmup": 1,
            "timing": "median of fixed samples",
            "memory": "maximum of fixed samples",
            "cache": "patrol.cache.clear() before each sample when present",
            "database": "800,000 work orders / 1,200,000 photos, SEED=20261227",
        },
        "list": list_page,
        "list_api": list_api,
        "pending": pending,
        "deep": deep,
        "dashboard": dashboard,
        "export": {
            "expected_rows": expected_rows,
            "samples": args.samples,
            "warmup": 1,
            "memory_samples_mib": [
                round(value / 1024 / 1024, 2) for value in memory_peaks
            ],
            "memory_max_mib": round(max(memory_peaks) / 1024 / 1024, 2),
            "memory_rows": memory_rows,
            "memory_streaming": memory_streaming,
            "time_samples_s": time_samples,
            "time_median_s": round(statistics.median(time_samples), 3),
            "time_rows": time_rows,
            "time_streaming": time_streaming,
        },
    }

    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    main()
