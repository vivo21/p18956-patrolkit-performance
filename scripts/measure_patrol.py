import argparse
import base64
import gc
import json
import os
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
from patrol import views  # noqa: E402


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


def _consume(response):
    if getattr(response, "streaming", False):
        return b"".join(response.streaming_content)
    return response.content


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
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    client = Client()
    list_api_response, list_api_calls, list_api_elapsed = _get(
        client,
        "/api/workorders/",
        {
            "site": 3,
            "status": "done",
            "date_from": "2025-01-01",
            "date_to": "2025-03-31",
            "page_size": 20,
        },
    )
    result = {
        "mode": args.mode,
        "branch": _git_branch(),
        "database": connection.settings_dict.get("NAME"),
        "python": sys.version.split()[0],
        "django": django.get_version(),
        "list": _describe(*_get(client, "/workorders/", {"page_size": 20}), explain=args.explain),
        "list_api": _describe(
            list_api_response,
            list_api_calls,
            list_api_elapsed,
            explain=args.explain,
        ),
    }

    pending_response, pending_calls, pending_elapsed = _get(
        client,
        "/api/workorders/",
        {"status": "pending", "date_from": "2025-01-01", "date_to": "2025-03-31", "page_size": 20},
    )
    result["pending"] = _describe(
        pending_response, pending_calls, pending_elapsed, explain=args.explain
    )

    if args.mode == "baseline":
        deep_params = {"page": 2501, "page_size": 20}
    else:
        created_at, pk = _cursor_row_at_offset(50000)
        deep_params = {"cursor": _encode_cursor(created_at, pk), "page_size": 20}
    deep_response, deep_calls, deep_elapsed = _get(client, "/api/workorders/", deep_params)
    result["deep"] = _describe(deep_response, deep_calls, deep_elapsed, explain=args.explain)
    result["deep"]["params"] = deep_params
    result["deep"]["offset_in_sql"] = any(
        "OFFSET" in sql.upper() for sql, _params in deep_calls
    )

    dashboard_params = {"start": "2025-01-01", "end": "2025-01-31", "site": 1}
    if "refresh_summary" in get_commands():
        call_command(
            "refresh_summary",
            start="2025-01-01",
            end="2025-01-31",
            site=1,
            verbosity=0,
        )
    dash_response, dash_calls, dash_elapsed = _get(
        client, "/api/dashboard/", dashboard_params
    )
    result["dashboard"] = {
        "status": dash_response.status_code,
        "queries": len(dash_calls),
        "elapsed_ms": round(dash_elapsed * 1000, 2),
        "sql": [sql for sql, _params in dash_calls],
        "touches_workorder": any(
            'FROM "PATROL_WORKORDER"' in sql.upper() for sql, _params in dash_calls
        ),
        "plans": [
            _explain(sql, params)
            for sql, params in dash_calls
            if args.explain
        ],
        "body": dash_response.json() if dash_response.status_code == 200 else None,
    }

    user = get_user_model().objects.filter(username="measure-staff").first()
    if user is None:
        user = get_user_model().objects.create_user(
            username="measure-staff", password="measure-only", is_staff=True
        )
    request = RequestFactory().get(
        "/export/", {"date_from": "2025-01-01", "date_to": "2025-04-04"}
    )
    request.user = user
    gc.collect()
    tracemalloc.start()
    memory_response = views.export_orders(request)
    memory_body = _consume(memory_response)
    _current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    time_request = RequestFactory().get(
        "/export/", {"date_from": "2025-01-01", "date_to": "2025-04-04"}
    )
    time_request.user = user
    started = time.perf_counter()
    export_response = views.export_orders(time_request)
    export_body = _consume(export_response)
    export_elapsed = time.perf_counter() - started
    result["export"] = {
        "expected_rows": _expected_export_count(),
        "memory_rows": memory_body.count(b"\n") - 1,
        "memory_peak_mib": round(peak / 1024 / 1024, 2),
        "memory_streaming": bool(getattr(memory_response, "streaming", False)),
        "time_rows": export_body.count(b"\n") - 1,
        "time_elapsed_s": round(export_elapsed, 2),
        "time_streaming": bool(getattr(export_response, "streaming", False)),
    }

    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    main()
