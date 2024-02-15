from typing import TypeVar

from django import template

register = template.Library()

T = TypeVar('T')


@register.filter
def raise_error_if_false(value: T, error_message="") -> T:
    if not value:
        raise ValueError(error_message or f"Expected a truthy value, not '{value}'")
    return value
