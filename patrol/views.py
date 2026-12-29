from datetime import date

from django.http import (
    HttpResponseBadRequest,
    HttpResponseForbidden,
    HttpResponseNotFound,
    JsonResponse,
    StreamingHttpResponse,
)
from django.shortcuts import redirect, render

from .export_stream import stream_export
from .filters import FilterError, parse_filters
from .models import Inspector, Site
from .pagination import CursorError, paginate_cursor
from .services import optimized_workorder_queryset, serialize_workorder
from .summary import dashboard_data


class NotFound(Exception):
    pass


def _validate_references(filters):
    if filters.site_id is not None and not Site.objects.filter(
        pk=filters.site_id
    ).exists():
        raise NotFound("site not found")
    if filters.assignee_id is not None and not Inspector.objects.filter(
        pk=filters.assignee_id
    ).exists():
        raise NotFound("assignee not found")


def _error_response(exc, html=False):
    if isinstance(exc, NotFound):
        if html:
            return HttpResponseNotFound("not found")
        return JsonResponse({"error": "not found"}, status=404)
    if html:
        return HttpResponseBadRequest("invalid parameter")
    return JsonResponse({"error": str(exc)}, status=400)


def _list_data(request):
    filters, base = parse_filters(request)
    total = base.count()
    if total == 0:
        _validate_references(filters)
    rows, meta = paginate_cursor(
        optimized_workorder_queryset(base), filters.cursor, filters.page_size
    )
    serialized = [serialize_workorder(order) for order in rows]
    return filters, serialized, {"count": total, "next_cursor": meta["next_cursor"]}


def home(request):
    return redirect("workorder-list")


def workorder_list_page(request):
    try:
        filters, rows, page = _list_data(request)
    except (FilterError, CursorError, NotFound) as exc:
        return _error_response(exc, html=True)
    return render(
        request,
        "patrol/workorder_list.html",
        {"rows": rows, "page": page, "filters": filters},
    )


def workorder_list_api(request):
    try:
        _filters, rows, page = _list_data(request)
    except (FilterError, CursorError, NotFound) as exc:
        return _error_response(exc)
    return JsonResponse(
        {
            "count": page["count"],
            "results": rows,
            "next_cursor": page["next_cursor"],
        }
    )


def _dashboard_bounds(request):
    try:
        start = date.fromisoformat(request.GET.get("start", "2025-01-01"))
        end = date.fromisoformat(request.GET.get("end", "2025-01-31"))
    except (TypeError, ValueError) as exc:
        raise FilterError("start and end must be YYYY-MM-DD dates") from exc
    site = request.GET.get("site")
    if site in (None, ""):
        site_id = None
    else:
        try:
            site_id = int(site)
        except (TypeError, ValueError) as exc:
            raise FilterError("site must be an integer") from exc
    return start, end, site_id


def dashboard_page(request):
    try:
        start, end, site_id = _dashboard_bounds(request)
    except FilterError as exc:
        return _error_response(exc, html=True)
    data = dashboard_data(start, end, site_id)
    return render(
        request,
        "patrol/dashboard.html",
        {
            "metrics": data["metrics"],
            "rows": data["rows"],
            "start": start,
            "end": end,
            "site_id": site_id,
        },
    )


def dashboard_api(request):
    try:
        start, end, site_id = _dashboard_bounds(request)
    except FilterError as exc:
        return _error_response(exc)
    data = dashboard_data(start, end, site_id)
    return JsonResponse(
        {
            "start": start.isoformat(),
            "end": end.isoformat(),
            "site": site_id,
            "metrics": data["metrics"],
            "rows": data["rows"],
        }
    )


def export_orders(request):
    if not request.user.is_staff:
        return HttpResponseForbidden("staff only")
    try:
        filters, base = parse_filters(request)
        _validate_references(filters)
    except FilterError as exc:
        return _error_response(exc)
    except NotFound as exc:
        return _error_response(exc)
    response = StreamingHttpResponse(
        stream_export(base), content_type="text/csv; charset=utf-8"
    )
    response["Content-Disposition"] = 'attachment; filename="workorders.csv"'
    return response
