from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone as dt_timezone

from django.db.models import Q

from .models import WorkOrder


@dataclass
class Filters:
    site_id: int | None
    assignee_id: int | None
    status: str | None
    date_from: date | None
    date_to: date | None
    q: str
    page: int
    page_size: int


def day_start(value: date) -> datetime:
    return datetime.combine(value, time.min, tzinfo=dt_timezone.utc)


def parse_filters(request):
    params = request.GET
    page_size = int(params.get("page_size", "20"))
    page = int(params.get("page", "1"))
    site_id = int(params["site"]) if params.get("site") else None
    assignee_id = int(params["assignee"]) if params.get("assignee") else None
    status = params.get("status") or None
    date_from = date.fromisoformat(params["date_from"]) if params.get("date_from") else None
    date_to = date.fromisoformat(params["date_to"]) if params.get("date_to") else None
    q = (params.get("q") or "").strip()

    queryset = WorkOrder.objects.all()
    if site_id is not None:
        queryset = queryset.filter(site_id=site_id)
    if assignee_id is not None:
        queryset = queryset.filter(assignee_id=assignee_id)
    if status is not None:
        queryset = queryset.filter(status=status)
    if date_from is not None:
        queryset = queryset.filter(created_at__gte=day_start(date_from))
    if date_to is not None:
        queryset = queryset.filter(
            created_at__lt=day_start(date_to + timedelta(days=1))
        )
    if q:
        queryset = queryset.filter(
            Q(title__icontains=q) | Q(device__code__icontains=q)
        )
    filters = Filters(
        site_id=site_id,
        assignee_id=assignee_id,
        status=status,
        date_from=date_from,
        date_to=date_to,
        q=q,
        page=page,
        page_size=page_size,
    )
    return filters, queryset
