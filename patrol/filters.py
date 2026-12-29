from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone as dt_timezone

from django.db.models import Q

from .models import WorkOrder


class FilterError(ValueError):
    pass


@dataclass
class Filters:
    site_id: int | None
    assignee_id: int | None
    status: str | None
    date_from: date | None
    date_to: date | None
    q: str
    cursor: str | None
    page_size: int


def day_start(value: date) -> datetime:
    return datetime.combine(value, time.min, tzinfo=dt_timezone.utc)


def parse_filters(request):
    params = request.GET

    def parse_int(name, default=None):
        raw = params.get(name)
        if raw in (None, ""):
            return default
        try:
            return int(raw)
        except (TypeError, ValueError) as exc:
            raise FilterError(f"{name} must be an integer") from exc

    def parse_date(name):
        raw = params.get(name)
        if not raw:
            return None
        try:
            return date.fromisoformat(raw)
        except (TypeError, ValueError) as exc:
            raise FilterError(f"{name} must be a YYYY-MM-DD date") from exc

    page_size = parse_int("page_size", 20)
    if page_size is None or not 1 <= page_size <= 100:
        raise FilterError("page_size must be between 1 and 100")
    site_id = parse_int("site")
    assignee_id = parse_int("assignee")
    status = params.get("status") or None
    if status is not None and status not in dict(WorkOrder.STATUS_CHOICES):
        raise FilterError("unknown status")
    date_from = parse_date("date_from")
    date_to = parse_date("date_to")
    if date_from and date_to and date_from > date_to:
        raise FilterError("date_from must not be after date_to")
    q = (params.get("q") or "").strip()
    cursor = params.get("cursor") or None

    queryset = WorkOrder.objects.filter(is_deleted=False)
    if site_id is not None:
        queryset = queryset.filter(site_id=site_id)
    if assignee_id is not None:
        queryset = queryset.filter(assignee_id=assignee_id)
    if status is not None:
        queryset = queryset.filter(status=status)
    if date_from is not None:
        queryset = queryset.filter(created_at__gte=day_start(date_from))
    if date_to is not None:
        queryset = queryset.filter(created_at__lt=day_start(date_to + timedelta(days=1)))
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
        cursor=cursor,
        page_size=page_size,
    )
    return filters, queryset
