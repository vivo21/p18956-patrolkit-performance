from django import template


register = template.Library()


@register.filter
def rate_percent(value):
    try:
        return f"{float(value) * 100:.1f}%"
    except (TypeError, ValueError):
        return "-"
