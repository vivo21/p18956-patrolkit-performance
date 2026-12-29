import csv
import io
from datetime import date, datetime, timezone

import pytest
from django.db.models import Count

import run as h
from patrol.models import WorkOrder


pytestmark = pytest.mark.django_db


class TestPermissionsAndValidation:
    def test_export_requires_staff_and_filter_combination(self, client, regular_client, staff_client):
        assert client.get("/export/").status_code == 403
        assert regular_client.get("/export/").status_code == 403
        start = datetime(2025, 1, 1, tzinfo=timezone.utc)
        end = datetime(2025, 2, 1, tzinfo=timezone.utc)
        busiest = (
            WorkOrder.objects.filter(
                site_id=3,
                status="done",
                assignee__isnull=False,
                created_at__gte=start,
                created_at__lt=end,
            )
            .values("assignee_id")
            .annotate(c=Count("id"))
            .order_by("-c")
            .first()
        )
        assert busiest
        params = {
            "site": 3,
            "status": "done",
            "assignee": busiest["assignee_id"],
            "date_from": "2025-01-01",
            "date_to": "2025-01-31",
        }
        response = staff_client.get("/export/", params)
        assert response.status_code == 200
        if getattr(response, "streaming", False):
            body = b"".join(response.streaming_content)
        else:
            body = response.content
        rows = list(csv.DictReader(io.StringIO(body.decode("utf-8"))))
        expected = h.expected_ids(
            site_id=3,
            status="done",
            assignee_id=busiest["assignee_id"],
            date_from=date(2025, 1, 1),
            date_to=date(2025, 1, 31),
        )
        assert [int(row["id"]) for row in rows] == expected
        assert all(row["status"] == "done" for row in rows)

    def test_invalid_parameters_and_404(self, client):
        client.raise_request_exception = False
        cases = [
            ({"page_size": "1"}, 200),
            ({"page_size": "100"}, 200),
            ({"page_size": "0"}, 400),
            ({"page_size": "101"}, 400),
            ({"page_size": "abc"}, 400),
            ({"site": "999999"}, 404),
            ({"assignee": "999999"}, 404),
            ({"status": "not-a-status"}, 400),
            ({"date_from": "not-a-date"}, 400),
            ({"cursor": "not-a-cursor"}, 400),
        ]
        for params, expected in cases:
            response = client.get("/api/workorders/", params)
            assert response.status_code == expected, (
                f"params={params!r} returned {response.status_code}, expected {expected}"
            )
