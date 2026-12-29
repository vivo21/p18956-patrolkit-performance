from datetime import datetime, time, timedelta, timezone as dt_timezone

from django.db.models import Count, IntegerField, OuterRef, Subquery, Value
from django.db.models.functions import Coalesce

from .models import Photo, WorkOrder


def optimized_workorder_queryset(queryset):
    photo_count = Subquery(
        Photo.objects.filter(work_order=OuterRef("pk"))
        .values("work_order")
        .annotate(c=Count("*"))
        .values("c"),
        output_field=IntegerField(),
    )
    return (
        queryset.select_related("site", "device", "assignee")
        .annotate(photo_count=Coalesce(photo_count, Value(0)))
    )


def serialize_workorder(order):
    photo_count = getattr(order, "photo_count", None)
    if photo_count is None:
        photo_count = order.photos.count()
    return {
        "id": order.id,
        "title": order.title,
        "status": order.status,
        "priority": order.priority,
        "created_at": order.created_at.isoformat(),
        "site": {"id": order.site_id, "name": order.site.name},
        "device": {
            "id": order.device_id,
            "code": order.device.code,
            "name": order.device.name,
        },
        "assignee": (
            {"id": order.assignee_id, "name": order.assignee.name}
            if order.assignee_id
            else None
        ),
        "photo_count": photo_count,
    }


def dashboard_metrics(start, end, site_id=None):
    start_at = datetime.combine(start, time.min, tzinfo=dt_timezone.utc)
    end_at = datetime.combine(end + timedelta(days=1), time.min, tzinfo=dt_timezone.utc)
    orders = WorkOrder.objects.filter(
        is_deleted=False, created_at__gte=start_at, created_at__lt=end_at
    )
    if site_id is not None:
        orders = orders.filter(site_id=site_id)
    total = orders.count()
    completed = orders.filter(status=WorkOrder.STATUS_DONE).count()
    pending = orders.filter(
        status__in=[WorkOrder.STATUS_PENDING, WorkOrder.STATUS_IN_PROGRESS]
    ).count()
    photos = Photo.objects.filter(work_order__in=orders).count()
    rate = round(completed / total, 4) if total else 0.0
    return {
        "orders": total,
        "completed": completed,
        "pending": pending,
        "photos": photos,
        "completion_rate": rate,
    }
