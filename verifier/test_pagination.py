import re
import statistics
import time
from datetime import date, datetime

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

import run as h
from patrol.models import WorkOrder


pytestmark = pytest.mark.django_db


class TestKeysetPagination:
    def test_first_page_returns_twenty_items(self, client):
        response = client.get(
            "/api/workorders/",
            {
                "site": 1,
                "date_from": "2025-01-01",
                "date_to": "2025-01-15",
                "page_size": 20,
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data["results"]) == 20
        ids = [row["id"] for row in data["results"]]
        assert len(set(ids)) == 20

    def test_deep_page_uses_keyset_and_is_fast(self, client):
        created_at, pk = h.cursor_row_at_offset(50000)
        cursor = h.encode_cursor(created_at, pk)
        expected = h.expected_after_cursor(created_at, pk, 20)
        params = {"cursor": cursor, "page_size": 20}
        # Warm up once, then take three timed samples and use the median.
        warmup = client.get("/api/workorders/", params)
        assert warmup.status_code == 200
        assert [row["id"] for row in warmup.json()["results"]] == expected
        samples = []
        for _ in range(3):
            with CaptureQueriesContext(connection) as captured:
                started = time.perf_counter()
                response = client.get("/api/workorders/", params)
                elapsed = time.perf_counter() - started
            assert response.status_code == 200
            data = response.json()
            assert [row["id"] for row in data["results"]] == expected, (
                "deep-page cursor did not resume strictly after the supplied position"
            )
            sql = h.rows_sql(captured.captured_queries)
            assert sql is not None
            assert not re.search(r"\bOFFSET\b", sql, re.IGNORECASE), (
                "deep page used OFFSET"
            )
            samples.append(elapsed)
        median = statistics.median(samples)
        print(
            "[sampling] test_deep_page_uses_keyset_and_is_fast "
            f"samples_s={[round(x, 4) for x in samples]} "
            f"median_s={median:.4f} n=3"
        )
        assert median < 1.0, (
            f"deep page median took {median:.3f}s "
            f"(samples={[round(x, 4) for x in samples]})"
        )

    def test_walk_all_pages_with_cursor(self, client):
        base = {
            "site": 1,
            "status": "done",
            "date_from": "2025-01-01",
            "date_to": "2025-01-05",
            "page_size": 50,
        }
        expected = h.expected_ids(
            site_id=1,
            status="done",
            date_from=date(2025, 1, 1),
            date_to=date(2025, 1, 5),
        )
        collected = []
        params = dict(base)
        for _ in range(100):
            response = client.get("/api/workorders/", params)
            assert response.status_code == 200
            data = response.json()
            assert "next_cursor" in data, "cursor pagination response lacks next_cursor"
            collected.extend(row["id"] for row in data["results"])
            if data["next_cursor"] is None:
                break
            params = dict(base)
            params["cursor"] = data["next_cursor"]
        assert len(collected) == len(set(collected)), "duplicate rows while paging"
        assert collected == expected, "cursor walk omitted or reordered rows"

    def test_deleting_row_during_paging_does_not_skip(self, client):
        base = {
            "site": 2,
            "status": "pending",
            "date_from": "2025-02-01",
            "date_to": "2025-02-10",
            "page_size": 20,
        }
        first = client.get("/api/workorders/", base)
        assert first.status_code == 200
        first_data = first.json()
        assert "next_cursor" in first_data
        cursor = first_data["next_cursor"]
        assert cursor
        last = first_data["results"][-1]
        expected_page_two = h.expected_after_cursor(
            datetime.fromisoformat(last["created_at"]),
            last["id"],
            20,
            site_id=2,
            status="pending",
            date_from=date(2025, 2, 1),
            date_to=date(2025, 2, 10),
        )
        page_two = client.get(
            "/api/workorders/", dict(base, cursor=cursor)
        )
        assert page_two.status_code == 200
        ids_before = [row["id"] for row in page_two.json()["results"]]
        assert ids_before == expected_page_two
        delete_id = first_data["results"][0]["id"]
        WorkOrder.objects.filter(pk=delete_id).update(is_deleted=True)
        page_two_again = client.get(
            "/api/workorders/", dict(base, cursor=cursor)
        )
        assert page_two_again.status_code == 200
        ids_after = [row["id"] for row in page_two_again.json()["results"]]
        assert ids_after == ids_before, "deleting rows before the cursor changed page two"
        assert delete_id not in ids_after

    def test_last_page_has_no_next_cursor(self, client):
        params = {
            "site": 12,
            "status": "cancelled",
            "date_from": "2025-01-01",
            "date_to": "2025-01-01",
            "page_size": 20,
        }
        with CaptureQueriesContext(connection) as captured:
            response = client.get("/api/workorders/", params)
        assert response.status_code == 200
        data = response.json()
        assert "next_cursor" in data
        assert data["next_cursor"] is None
        expected_count = h.count_expected(
            site_id=12,
            status="cancelled",
            date_from=date(2025, 1, 1),
            date_to=date(2025, 1, 1),
        )
        assert data["count"] == expected_count
        assert len(data["results"]) == expected_count
        sql = h.rows_sql(captured.captured_queries)
        assert sql is not None
        assert not re.search(r"\bOFFSET\b", sql, re.IGNORECASE)
