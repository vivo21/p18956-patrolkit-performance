from datetime import date

from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render

from .export import build_csv
from .filters import parse_filters
from .pagination import paginate
from .services import dashboard_metrics, serialize_workorder


def home(request):
    return redirect("workorder-list")


def _list_context(request):
    filters, queryset = parse_filters(request)
    page, meta = paginate(queryset, filters.page, filters.page_size)
    rows = [serialize_workorder(order) for order in page]
    return filters, rows, meta


def workorder_list_page(request):
    filters, rows, meta = _list_context(request)
    return render(
        request,
        "patrol/workorder_list.html",
        {"rows": rows, "page": meta, "filters": filters},
    )


def workorder_list_api(request):
    filters, rows, meta = _list_context(request)
    return JsonResponse(
        {
            "count": meta["count"],
            "results": rows,
            "page": meta["page"],
            "page_size": meta["page_size"],
            "next_page": meta["next_page"],
            "previous_page": meta["previous_page"],
        }
    )


def _dashboard_bounds(request):
    start = date.fromisoformat(request.GET.get("start", "2025-01-01"))
    end = date.fromisoformat(request.GET.get("end", "2025-01-31"))
    site = request.GET.get("site")
    return start, end, int(site) if site else None


def dashboard_page(request):
    start, end, site_id = _dashboard_bounds(request)
    metrics = dashboard_metrics(start, end, site_id)
    return render(
        request,
        "patrol/dashboard.html",
        {"metrics": metrics, "start": start, "end": end, "site_id": site_id},
    )


def dashboard_api(request):
    start, end, site_id = _dashboard_bounds(request)
    metrics = dashboard_metrics(start, end, site_id)
    return JsonResponse(
        {
            "start": start.isoformat(),
            "end": end.isoformat(),
            "site": site_id,
            "metrics": metrics,
        }
    )


def export_orders(request):
    _filters, queryset = parse_filters(request)
    csv_text = build_csv(queryset)
    response = HttpResponse(csv_text, content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="workorders.csv"'
    return response
