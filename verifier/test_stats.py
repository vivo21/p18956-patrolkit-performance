import uuid
from datetime import date, datetime, timezone

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

import run as h
from patrol.models import Device, Photo, Site, WorkOrder


pytestmark = pytest.mark.django_db


def _refresh(start, end, site=None, backfill=False):
    if not h.command_exists("refresh_summary"):
        pytest.fail("refresh_summary management command is missing")
    try:
        h.call_refresh(start, end, site=site, backfill=backfill)
    except Exception as exc:  # pragma: no cover - failure path
        pytest.fail(f"refresh_summary failed: {exc}")


def _rows_for_compare(rows):
    keys = ("day", "site_id", "site_name", "orders", "completed", "pending", "photos")
    return sorted(
        [{key: row.get(key) for key in keys} for row in rows],
        key=lambda item: (item["day"], item["site_id"]),
    )


class TestDashboardAndSummary:
    def test_dashboard_metrics_reconcile_with_detail(self, client):
        response = client.get(
            "/api/dashboard/",
            {"start": "2025-01-01", "end": "2025-01-31", "site": 1},
        )
        assert response.status_code == 200
        metrics = response.json()["metrics"]
        expected = h.detail_metrics(
            date(2025, 1, 1), date(2025, 1, 31), site_id=1
        )
        for key in ("orders", "completed", "pending", "photos", "completion_rate"):
            assert metrics[key] == expected[key], f"{key} does not reconcile with detail SQL"

    def test_daily_site_breakdown_matches_detail_and_uses_summary(self, client):
        _refresh("2025-01-01", "2025-01-31", site=1)
        with CaptureQueriesContext(connection) as captured:
            response = client.get(
                "/api/dashboard/",
                {"start": "2025-01-01", "end": "2025-01-31", "site": 1},
            )
        assert response.status_code == 200
        data = response.json()
        assert "rows" in data and data["rows"], "dashboard row breakdown is missing"
        expected = h.detail_rows(
            date(2025, 1, 1), date(2025, 1, 31), site_id=1
        )
        assert _rows_for_compare(data["rows"]) == _rows_for_compare(expected)
        statements = " ".join(query["sql"].upper() for query in captured.captured_queries)
        assert 'FROM "PATROL_WORKORDER"' not in statements, (
            "dashboard still scans the work-order table after summary refresh"
        )

    def test_refresh_summary_is_idempotent(self, client):
        _refresh("2025-01-01", "2025-01-31", site=1)
        url = "/api/dashboard/"
        params = {"start": "2025-01-01", "end": "2025-01-31", "site": 1}
        first = client.get(url, params).json()
        _refresh("2025-01-01", "2025-01-31", site=1)
        second = client.get(url, params).json()
        assert first["metrics"] == second["metrics"]
        assert first["rows"] == second["rows"]
        expected = h.detail_rows(date(2025, 1, 1), date(2025, 1, 31), site_id=1)
        assert len(second["rows"]) == len(expected)
        keys = [(row["day"], row["site_id"]) for row in second["rows"]]
        assert len(keys) == len(set(keys)), "summary refresh produced duplicate day/site rows"

    def test_missing_day_backfill(self, client):
        site = Site.objects.order_by("id").first()
        device = Device.objects.filter(site=site).first()
        created_at = datetime(2026, 2, 15, 12, 0, 0, tzinfo=timezone.utc)
        order = WorkOrder.objects.create(
            title="BACKFILL-" + uuid.uuid4().hex[:10],
            description="missing-day fixture",
            status=WorkOrder.STATUS_DONE,
            priority=2,
            created_at=created_at,
            updated_at=created_at,
            closed_at=created_at,
            is_deleted=False,
            site=site,
            device=device,
            assignee=None,
        )
        Photo.objects.create(
            work_order=order,
            path="https://photos.invalid/backfill.jpg",
            taken_at=created_at,
        )
        _refresh("2026-02-01", "2026-02-28", site=site.id, backfill=True)
        response = client.get(
            "/api/dashboard/",
            {"start": "2026-02-15", "end": "2026-02-15", "site": site.id},
        )
        assert response.status_code == 200
        data = response.json()
        expected = h.detail_metrics(
            date(2026, 2, 15), date(2026, 2, 15), site_id=site.id
        )
        for key in ("orders", "completed", "pending", "photos"):
            assert data["metrics"][key] == expected[key]
        assert any(row["day"] == "2026-02-15" for row in data.get("rows", []))

    def test_cross_month_boundary(self, client):
        site = Site.objects.get(pk=2)
        device = Device.objects.filter(site=site).first()
        for stamp in (
            datetime(2025, 1, 31, 23, 59, 59, tzinfo=timezone.utc),
            datetime(2025, 2, 1, 0, 0, 0, tzinfo=timezone.utc),
        ):
            WorkOrder.objects.create(
                title="BOUNDARY-" + uuid.uuid4().hex[:8],
                description="UTC midnight boundary fixture",
                status=WorkOrder.STATUS_DONE,
                priority=2,
                created_at=stamp,
                updated_at=stamp,
                closed_at=stamp,
                is_deleted=False,
                site=site,
                device=device,
                assignee=None,
            )
        _refresh("2025-01-31", "2025-02-01", site=2)
        response = client.get(
            "/api/dashboard/",
            {"start": "2025-01-31", "end": "2025-02-01", "site": 2},
        )
        assert response.status_code == 200
        data = response.json()
        days = sorted(row["day"] for row in data["rows"])
        assert days == ["2025-01-31", "2025-02-01"]
        expected_rows = h.detail_rows(
            date(2025, 1, 31), date(2025, 2, 1), site_id=2
        )
        assert _rows_for_compare(data["rows"]) == _rows_for_compare(expected_rows)
        expected = h.detail_metrics(
            date(2025, 1, 31), date(2025, 2, 1), site_id=2
        )
        for key in ("orders", "completed", "pending", "photos"):
            assert data["metrics"][key] == expected[key]
