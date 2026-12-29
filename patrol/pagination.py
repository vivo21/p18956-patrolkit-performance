import base64
from datetime import datetime, timezone as dt_timezone


class CursorError(ValueError):
    pass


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


def paginate_offset(ordered_queryset, base_queryset, page, page_size):
    start = (page - 1) * page_size
    rows = list(ordered_queryset[start : start + page_size])
    total = base_queryset.count()
    meta = {
        "count": total,
        "page": page,
        "page_size": page_size,
        "next_page": page + 1 if start + page_size < total else None,
        "previous_page": page - 1 if page > 1 else None,
    }
    return rows, meta
