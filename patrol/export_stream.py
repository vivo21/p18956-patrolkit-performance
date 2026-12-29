import csv
import io

from .export import CSV_HEADER, export_queryset


def _row(order):
    return [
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


def stream_export(queryset):
    header_buffer = io.StringIO()
    writer = csv.writer(header_buffer, lineterminator="\n")
    writer.writerow(CSV_HEADER)
    yield header_buffer.getvalue().encode("utf-8")
    for order in export_queryset(queryset).iterator(chunk_size=2000):
        buffer = io.StringIO()
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(_row(order))
        yield buffer.getvalue().encode("utf-8")
