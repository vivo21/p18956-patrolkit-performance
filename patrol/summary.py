from datetime import datetime, time, timedelta, timezone as dt_timezone

from django.db import connection, transaction
from django.utils import timezone

from .models import DailySiteSummary
from .services import dashboard_metrics


def _bounds(start, end):
    start_at = datetime.combine(start, time.min, tzinfo=dt_timezone.utc)
    end_at = datetime.combine(
        end + timedelta(days=1), time.min, tzinfo=dt_timezone.utc
    )
    return start_at, end_at


def aggregate_rows(start, end, site_id=None):
    start_at, end_at = _bounds(start, end)
    params = [start_at, end_at]
    site_sql = ""
    if site_id is not None:
        site_sql = " AND w.site_id = %s"
        params.append(site_id)
    sql = (
        "SELECT (w.created_at AT TIME ZONE 'UTC')::date AS day, w.site_id, "
        "COUNT(DISTINCT w.id) AS orders, "
        "COUNT(DISTINCT w.id) FILTER (WHERE w.status = 'done') AS completed, "
        "COUNT(DISTINCT w.id) FILTER "
        "(WHERE w.status IN ('pending', 'in_progress')) AS pending, "
        "COUNT(p.id) AS photos "
        "FROM patrol_workorder w "
        "LEFT JOIN patrol_photo p ON p.work_order_id = w.id "
        "WHERE w.is_deleted = false AND w.created_at >= %s "
        "AND w.created_at < %s"
        + site_sql
        + " GROUP BY 1, w.site_id ORDER BY 1, w.site_id"
    )
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        return [
            {
                "day": row[0],
                "site_id": row[1],
                "orders": row[2],
                "completed": row[3],
                "pending": row[4],
                "photos": row[5],
            }
            for row in cursor.fetchall()
        ]


def refresh_summary(start, end, site_id=None, backfill=False):
    rows = aggregate_rows(start, end, site_id)
    with transaction.atomic():
        existing = set()
        scoped = DailySiteSummary.objects.filter(day__gte=start, day__lte=end)
        if site_id is not None:
            scoped = scoped.filter(site_id=site_id)
        if backfill:
            existing = set(scoped.values_list("day", "site_id"))
        else:
            scoped.delete()
        objects = [
            DailySiteSummary(
                day=row["day"],
                site_id=row["site_id"],
                orders=row["orders"],
                completed=row["completed"],
                pending=row["pending"],
                photos=row["photos"],
                updated_at=timezone.now(),
            )
            for row in rows
            if (row["day"], row["site_id"]) not in existing
        ]
        if objects:
            DailySiteSummary.objects.bulk_create(objects, batch_size=1000)
    return len(objects)


def dashboard_data(start, end, site_id=None):
    queryset = DailySiteSummary.objects.filter(day__gte=start, day__lte=end)
    if site_id is not None:
        queryset = queryset.filter(site_id=site_id)
    rows = list(
        queryset.order_by("day", "site_id").values(
            "day",
            "site_id",
            "site__name",
            "orders",
            "completed",
            "pending",
            "photos",
        )
    )
    if not rows:
        return {"metrics": dashboard_metrics(start, end, site_id), "rows": []}
    orders = sum(row["orders"] for row in rows)
    completed = sum(row["completed"] for row in rows)
    pending = sum(row["pending"] for row in rows)
    photos = sum(row["photos"] for row in rows)
    metrics = {
        "orders": orders,
        "completed": completed,
        "pending": pending,
        "photos": photos,
        "completion_rate": round(completed / orders, 4) if orders else 0.0,
    }
    return {
        "metrics": metrics,
        "rows": [
            {
                "day": row["day"].isoformat(),
                "site_id": row["site_id"],
                "site_name": row["site__name"],
                "orders": row["orders"],
                "completed": row["completed"],
                "pending": row["pending"],
                "photos": row["photos"],
            }
            for row in rows
        ],
    }
