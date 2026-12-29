import base64
from datetime import datetime, timezone as dt_timezone

from django.db.models import Q


class CursorError(ValueError):
    pass


def encode_cursor(created_at, pk):
    normalised = created_at.astimezone(dt_timezone.utc).isoformat()
    raw = f"{normalised}|{int(pk)}".encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_cursor(value):
    try:
        padded = value + "=" * (-len(value) % 4)
        raw = base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8")
        created_at, pk = raw.rsplit("|", 1)
        parsed = datetime.fromisoformat(created_at)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt_timezone.utc)
        return parsed.astimezone(dt_timezone.utc), int(pk)
    except Exception as exc:
        raise CursorError("invalid cursor") from exc


def paginate_cursor(queryset, cursor, page_size):
    ordered = queryset.order_by("-created_at", "-id")
    if cursor:
        created_at, pk = decode_cursor(cursor)
        ordered = ordered.filter(
            Q(created_at__lt=created_at)
            | Q(created_at=created_at, id__lt=pk)
        )
    rows = list(ordered[: page_size + 1])
    has_next = len(rows) > page_size
    rows = rows[:page_size]
    next_cursor = (
        encode_cursor(rows[-1].created_at, rows[-1].id)
        if has_next and rows
        else None
    )
    return rows, {"next_cursor": next_cursor}
