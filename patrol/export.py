import csv
import io

from django.db.models import Count, IntegerField, OuterRef, Subquery, Value
from django.db.models.functions import Coalesce

from .models import Photo


CSV_HEADER = [
    "id",
    "title",
    "status",
    "priority",
    "site",
    "device_code",
    "device_name",
    "assignee",
    "photo_count",
    "created_at",
]


def export_queryset(queryset):
    photo_count = Subquery(
        Photo.objects.filter(work_order=OuterRef("pk"))
        .values("work_order")
        .annotate(c=Count("*"))
        .values("c")
    )
    return (
        queryset.filter(is_deleted=False)
        .select_related("site", "device", "assignee")
        .annotate(photo_count=Coalesce(photo_count, Value(0)))
        .order_by("-created_at", "-id")
    )


def build_csv(queryset):
    """Build the complete CSV in memory (the known slow export path)."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(CSV_HEADER)
    rows = []
    for order in export_queryset(queryset):
        rows.append(
            [
                order.id,
                order.title,
                order.status,
                order.priority,
                order.site.name,
                order.device.code,
                order.device.name,
                order.assignee.name if order.assignee_id else "",
                order.photo_count,
                order.created_at.isoformat(),
            ]
        )
    writer.writerows(rows)
    return buffer.getvalue()
