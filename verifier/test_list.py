import re
import uuid
from datetime import datetime, timezone

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

import run as h
from patrol.models import Device, Site, WorkOrder


pytestmark = pytest.mark.django_db


class TestListContracts:
    def test_list_page_query_count_at_most_two(self, client):
        with CaptureQueriesContext(connection) as captured:
            response = client.get("/workorders/", {"page_size": 20})
        assert response.status_code == 200
        assert len(captured.captured_queries) <= 2, (
            f"list page emitted {len(captured.captured_queries)} SQL statements; "
            "the budget is 2"
        )

    def test_list_select_related_effective(self, client):
        with CaptureQueriesContext(connection) as captured:
            response = client.get("/api/workorders/", {"site": 1, "page_size": 100})
        assert response.status_code == 200
        data = response.json()
        assert len(data["results"]) == 100
        assert len(captured.captured_queries) <= 2, (
            f"API emitted {len(captured.captured_queries)} SQL statements"
        )
        joined = " ".join(query["sql"] for query in captured.captured_queries).upper()
        assert 'JOIN "PATROL_DEVICE"' in joined
        assert 'JOIN "PATROL_INSPECTOR"' in joined
        assert any(row["site"]["name"] for row in data["results"])
        assert any(row["device"]["code"] for row in data["results"])
        assert any(row["assignee"] is None for row in data["results"]), (
            "null assignee must be serialized and paginated like any other row"
        )

    def test_list_photo_count_correct_and_aggregated(self, client):
        with CaptureQueriesContext(connection) as captured:
            response = client.get("/api/workorders/", {"site": 2, "page_size": 10})
        assert response.status_code == 200
        data = response.json()
        assert data["results"]
        from patrol.models import Photo

        for row in data["results"]:
            expected = Photo.objects.filter(work_order_id=row["id"]).count()
            assert row["photo_count"] == expected
        statements = [query["sql"].upper() for query in captured.captured_queries]
        assert any(
            'FROM "PATROL_WORKORDER"' in sql
            and '"PATROL_PHOTO"' in sql
            and "COUNT" in sql
            for sql in statements
        ), "photo_count must be aggregated in the work-order query"

    def test_soft_deleted_orders_are_filtered(self, client):
        site = Site.objects.order_by("id").first()
        device = Device.objects.filter(site=site).first()
        title = "DELETED-" + uuid.uuid4().hex[:12]
        created_at = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        WorkOrder.objects.create(
            title=title,
            description="soft-deleted fixture",
            status=WorkOrder.STATUS_PENDING,
            priority=1,
            created_at=created_at,
            updated_at=created_at,
            is_deleted=True,
            site=site,
            device=device,
            assignee=None,
        )
        response = client.get("/api/workorders/", {"q": title, "page_size": 10})
        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 0
        assert data["results"] == []

    def test_same_second_ordering_uses_id_desc(self, client):
        site = Site.objects.order_by("id").first()
        device = Device.objects.filter(site=site).first()
        prefix = "TIE-" + uuid.uuid4().hex[:10]
        created_at = datetime(2026, 2, 1, 12, 0, 0, tzinfo=timezone.utc)
        ids = []
        for index in range(3):
            order = WorkOrder.objects.create(
                title=f"{prefix}-{index}",
                description="same-second fixture",
                status=WorkOrder.STATUS_PENDING,
                priority=1,
                created_at=created_at,
                updated_at=created_at,
                is_deleted=False,
                site=site,
                device=device,
                assignee=None,
            )
            ids.append(order.id)
        with CaptureQueriesContext(connection) as captured:
            response = client.get("/api/workorders/", {"q": prefix, "page_size": 10})
        assert response.status_code == 200
        data = response.json()
        assert [row["id"] for row in data["results"]] == sorted(ids, reverse=True)
        statements = [query["sql"] for query in captured.captured_queries]
        assert any(
            re.search(r'ORDER BY .*"id" DESC', sql, re.IGNORECASE) for sql in statements
        ), "same-second ties must fall back to id DESC"

    def test_empty_result(self, client):
        response = client.get(
            "/api/workorders/",
            {"date_from": "2030-01-01", "date_to": "2030-01-01"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 0
        assert data["results"] == []
