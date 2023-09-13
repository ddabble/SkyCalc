from django import template
from django.http import QueryDict

register = template.Library()


@register.simple_tag
def build_query(current_query_params: QueryDict, **add_or_replace_params) -> str:
    query_params = current_query_params.copy()
    for param, value in add_or_replace_params.items():
        query_params[param] = value
    return query_params.urlencode()
