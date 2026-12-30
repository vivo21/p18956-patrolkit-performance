import csv
import gc
import io
import statistics
import time
import tracemalloc
from datetime import date

import pytest
from django.test import RequestFactory
from django.urls import resolve

import run as h


pytestmark = pytest.mark.django_db

SAMPLES = 3
EXPORT_PARAMS = {"date_from": "2025-01-01", "date_to": "2025-04-04"}


def _consume(response):
    if getattr(response, "streaming", False):
        return b"".join(response.streaming_content)
    return response.content


def _drain(response):
    """Consume the response without keeping the whole CSV body in memory."""
    if getattr(response, "streaming", False):
        newlines = 0
        for chunk in response.streaming_content:
            newlines += chunk.count(b"\n")
        return newlines
    return response.content.count(b"\n")


def _export_request(user, params):
    """Build a staff request for the /export/ URL and resolve its view.

    The verifier must not depend on the internal view function name. Any
    implementation that maps /export/ to a function view, a renamed view or a
    class-based view is accepted as long as the HTTP contract holds.
    """
    request = RequestFactory().get("/export/", params)
    request.user = user
    match = resolve("/export/")
    request.resolver_match = match
    return request, match.func


class TestStreamingExport:
    def test_export_row_count_matches_detail(self, staff_client):
        response = staff_client.get(
            "/export/",
            {
                "site": 1,
                "date_from": "2025-01-01",
                "date_to": "2025-01-01",
            },
        )
        assert response.status_code == 200
        assert response["Content-Type"].startswith("text/csv")
        rows = list(csv.DictReader(io.StringIO(_consume(response).decode("utf-8"))))
        expected = h.count_expected(
            site_id=1,
            date_from=date(2025, 1, 1),
            date_to=date(2025, 1, 1),
        )
        assert len(rows) == expected
        assert rows[0]["id"] and rows[0]["device_code"] and rows[0]["status"]
        assert any(row["assignee"] == "" for row in rows), (
            "null assignee must become an empty CSV cell"
        )

    def test_export_memory_bounded(self, django_user_model):
        user = django_user_model.objects.create_user(
            username="export-memory", password="x", is_staff=True
        )
        peaks = []
        streaming = []
        for _ in range(SAMPLES):
            request, view = _export_request(user, EXPORT_PARAMS)
            gc.collect()
            tracemalloc.start()
            response = view(request)
            _drain(response)
            _current, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            assert response.status_code == 200
            streaming.append(bool(getattr(response, "streaming", False)))
            peaks.append(peak)
        max_peak = max(peaks)
        print(
            "[sampling] test_export_memory_bounded "
            f"samples_mib={[round(p / 1024 / 1024, 2) for p in peaks]} "
            f"max_mib={max_peak / 1024 / 1024:.2f} n={SAMPLES}"
        )
        assert all(streaming), "export must use a streaming response"
        assert max_peak < 160 * 1024 * 1024, (
            f"export peak memory was {max_peak / 1024 / 1024:.1f} MiB "
            f"(samples={[round(p / 1024 / 1024, 2) for p in peaks]})"
        )

    def test_export_200k_rows_is_streaming_and_fast(self, django_user_model):
        user = django_user_model.objects.create_user(
            username="export-time", password="x", is_staff=True
        )
        expected = h.count_expected(
            date_from=date(2025, 1, 1), date_to=date(2025, 4, 4)
        )
        # One full export warms the connection and PostgreSQL buffers; the
        # three timed samples below are what the median is computed from.
        warm_request, warm_view = _export_request(user, EXPORT_PARAMS)
        warm_response = warm_view(warm_request)
        assert getattr(warm_response, "streaming", False) is True
        assert _drain(warm_response) - 1 == expected
        samples = []
        for _ in range(SAMPLES):
            request, view = _export_request(user, EXPORT_PARAMS)
            started = time.perf_counter()
            response = view(request)
            newlines = _drain(response)
            elapsed = time.perf_counter() - started
            rows = newlines - 1
            assert rows == expected
            assert getattr(response, "streaming", False) is True, (
                "export must use a streaming response"
            )
            samples.append(elapsed)
        median = statistics.median(samples)
        print(
            "[sampling] test_export_200k_rows_is_streaming_and_fast "
            f"samples_s={[round(x, 3) for x in samples]} "
            f"median_s={median:.3f} n={SAMPLES}"
        )
        assert median < 30.0, (
            f"200k-row export median took {median:.1f}s "
            f"(samples={[round(x, 3) for x in samples]})"
        )
