def paginate(queryset, page, page_size):
    start = (page - 1) * page_size
    rows = list(queryset[start : start + page_size])
    total = queryset.count()
    has_next = start + page_size < total
    meta = {
        "count": total,
        "page": page,
        "page_size": page_size,
        "next_page": page + 1 if has_next else None,
        "previous_page": page - 1 if page > 1 else None,
    }
    return rows, meta
