from django.db import connection

from .models import DailySiteMV
from .services import dashboard_metrics


def refresh_summary(start, end, site_id=None, backfill=False):
    """Refresh the daily/site materialized view.

    The arguments mirror the summary-table implementation's command contract;
    the materialized view refresh rebuilds every day and site atomically.
    """
    with connection.cursor() as cursor:
        cursor.execute("REFRESH MATERIALIZED VIEW patrol_daily_site_mv")
        cursor.execute("SELECT COUNT(*) FROM patrol_daily_site_mv")
        return cursor.fetchone()[0]


def dashboard_data(start, end, site_id=None):
    queryset = DailySiteMV.objects.filter(day__gte=start, day__lte=end)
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
