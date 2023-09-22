from django import template
from django.http import QueryDict

register = template.Library()


@register.simple_tag
def build_query(current_query_params: QueryDict, **add_or_replace_params) -> str:
    query_params = current_query_params.copy()
    for param, value in add_or_replace_params.items():
        query_params[param] = value
    return query_params.urlencode()


@register.simple_tag
def get_absolute_uri_for_path(request, path: str):
    """
    :param request: The request object.
    :param path: The path to append to the request's scheme and host.
    :return: The absolute URI of the provided path.
    """
    if not request:
        return ""
    return request.build_absolute_uri(path)


@register.simple_tag
def get_absolute_uri_no_query(request):
    """
    :param request: The request object.
    :return: The absolute URI of the requested page, without any query parameters.
    """
    if not request:
        return ""
    return get_absolute_uri_for_path(request, request.path)
