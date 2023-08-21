from django import template
from django.http import QueryDict

register = template.Library()


@register.simple_tag
def build_query(current_query_params: QueryDict, **add_or_replace_params):
    query_params = current_query_params.copy()
    for param, value in add_or_replace_params.items():
        query_params[param] = value
    return query_params.urlencode()


@register.simple_tag
def build_order_by_query(current_query_params: QueryDict, *, order_by: str):
    current_order_by: str = current_query_params.get('order_by')
    if current_order_by and current_order_by.removeprefix('-') == order_by:
        is_currently_reverse = current_order_by.startswith('-')
        order_by = f"{'' if is_currently_reverse else '-'}{order_by}"
    return build_query(current_query_params, order_by=order_by)
