import pytest
from django.db import connection
from django.db.models import Count

import run as h
from patrol.models import WorkOrder


pytestmark = pytest.mark.django_db


class _Capture:
    def __init__(self):
        self.calls = []

    def __call__(self, execute, sql, params, many, context):
        self.calls.append((sql, params))
        return execute(sql, params, many, context)


def _capture_rows_sql(client, params):
    capture = _Capture()
    with connection.execute_wrapper(capture):
        response = client.get("/api/workorders/", params)
    assert response.status_code == 200
    candidates = [
        (sql, sql_params)
        for sql, sql_params in capture.calls
        if 'FROM "patrol_workorder"' in sql and "LIMIT" in sql
    ]
    assert candidates, "no work-order rows query was captured"
    return candidates[-1]


def _explain(sql, params):
    with connection.cursor() as cursor:
        cursor.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + sql, params)
        raw = cursor.fetchone()[0]
    import json

    return json.loads(raw) if isinstance(raw, str) else raw


class TestIndexesAndPlans:
    def test_site_status_date_uses_composite_index(self, client):
        sql, params = _capture_rows_sql(
            client,
            {
                "site": 3,
                "status": "done",
                "date_from": "2025-01-01",
                "date_to": "2025-03-31",
                "page_size": 20,
            },
        )
        plan = _explain(sql, params)
        assert not h.plan_has_seq_scan(plan), "site+status+date query used a sequential scan"
        index_defs = " || ".join(definition for _, definition in h.index_definitions())
        assert "(site_id, status, created_at" in index_defs

    def test_unfinished_partial_index_used(self, client):
        sql, params = _capture_rows_sql(
            client,
            {
                "status": "pending",
                "date_from": "2025-01-01",
                "date_to": "2025-03-31",
                "page_size": 20,
            },
        )
        plan = _explain(sql, params)
        assert not h.plan_has_seq_scan(plan), "pending query used a sequential scan"
        partial = [
            definition
            for _, definition in h.index_definitions()
            if " where " in definition
            and "status" in definition
            and "is_deleted" in definition
        ]
        assert partial, "no partial index for unfinished work orders exists"

    def test_assignee_date_query_avoids_seq_scan(self, client):
        busiest = (
            WorkOrder.objects.filter(is_deleted=False, assignee__isnull=False)
            .values("assignee_id")
            .annotate(c=Count("id"))
            .order_by("-c")
            .first()
        )
        assert busiest
        sql, params = _capture_rows_sql(
            client,
            {
                "assignee": busiest["assignee_id"],
                "date_from": "2025-01-01",
                "date_to": "2025-03-31",
                "page_size": 20,
            },
        )
        plan = _explain(sql, params)
        assert not h.plan_has_seq_scan(plan), "assignee+date query used a sequential scan"
        index_defs = " || ".join(definition for _, definition in h.index_definitions())
        assert "(assignee_id, created_at" in index_defs

    def test_index_column_order_matches_filters(self):
        definitions = [definition for _, definition in h.index_definitions()]
        joined = " || ".join(definitions)
        assert "(site_id, status, created_at" in joined, (
            "expected a composite index with columns in order: site_id, status, created_at"
        )
        assert "(assignee_id, created_at" in joined, (
            "expected a composite index with columns in order: assignee_id, created_at"
        )
        assert any(
            " where " in definition
            and "status" in definition
            and "is_deleted" in definition
            for definition in definitions
        ), "expected a partial index for unfinished, non-deleted work orders"

    def test_plan_after_analyze_stays_indexed(self, client):
        with connection.cursor() as cursor:
            cursor.execute("ANALYZE patrol_workorder")
            cursor.execute("ANALYZE patrol_photo")
        sql, params = _capture_rows_sql(
            client,
            {
                "site": 5,
                "status": "done",
                "date_from": "2025-01-01",
                "date_to": "2025-03-31",
                "page_size": 20,
            },
        )
        plan = _explain(sql, params)
        assert not h.plan_has_seq_scan(plan), "plan regressed to a sequential scan after ANALYZE"
        definitions = {name: definition for name, definition in h.index_definitions()}
        used = h.plan_index_names(plan)
        assert any(
            "(site_id, status, created_at" in definitions.get(name, "")
            for name in used
        ), "after ANALYZE the composite (site_id, status, created_at) index was not used"
