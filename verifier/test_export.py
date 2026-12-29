import csv
import gc
import io
import time
import tracemalloc
from datetime import date

import pytest
from django.test import RequestFactory

import run as h
from patrol import views


pytestmark = pytest.mark.django_db


def _consume(response):
    if getattr(response, "streaming", False):
        return b"".join(response.streaming_content)
    return response.content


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
        request = RequestFactory().get(
            "/export/",
            {"date_from": "2025-01-01", "date_to": "2025-04-04"},
        )
        request.user = user
        gc.collect()
        tracemalloc.start()
        response = views.export_orders(request)
        _consume(response)
        _current, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        assert peak < 160 * 1024 * 1024, (
            f"export peak memory was {peak / 1024 / 1024:.1f} MiB"
        )

    def test_export_200k_rows_is_streaming_and_fast(self, django_user_model):
        user = django_user_model.objects.create_user(
            username="export-time", password="x", is_staff=True
        )
        params = {"date_from": "2025-01-01", "date_to": "2025-04-04"}
        request = RequestFactory().get("/export/", params)
        request.user = user
        started = time.perf_counter()
        response = views.export_orders(request)
        body = _consume(response)
        elapsed = time.perf_counter() - started
        rows = body.count(b"\n") - 1
        expected = h.count_expected(
            date_from=date(2025, 1, 1), date_to=date(2025, 4, 4)
        )
        assert rows == expected
        assert getattr(response, "streaming", False) is True, (
            "export must use a streaming response"
        )
        assert elapsed < 30.0, f"200k-row export took {elapsed:.1f}s"
