from django import template
from django.http import QueryDict

register = template.Library()


@register.inclusion_tag('calc/minion_table__header_cell.html', takes_context=True)
def minion_table_header_cell(context, *, order_by: str = None, title: str = None) -> dict:
    order_by = order_by or context['order_by']
    title = title or context['title']
    current_query_params: QueryDict = context['current_query_params']
    order_by_query_param = current_query_params.get('order_by')
    return {
        'order_by': order_by,
        'title': title,
        'sorted_ascending': order_by == order_by_query_param,
        'sorted_descending': f'-{order_by}' == order_by_query_param,
        'current_query_params': current_query_params,
    }
