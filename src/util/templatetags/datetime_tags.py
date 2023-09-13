from collections.abc import Callable
from typing import Any

from django import template
from django.utils import timezone

from ..datetime_utils import (
    iso_date_format, iso_datetime_format, long_date_format, long_datetime_format, short_date_format,
    short_datetime_format, time_format,
)

register = template.Library()


@register.simple_tag
def iso_localtime() -> str:
    return iso_datetime_format(timezone.localtime())


@register.simple_tag
def iso_localdate() -> str:
    return iso_date_format(timezone.localdate())


def _format_helper(value, format_func: Callable[[Any], str]) -> str:
    if value in {None, ""}:
        return ""
    return format_func(value)


# The following datetime filters don't require `expects_localtime=True`,
# because they deal with both naive and aware datetimes properly

@register.filter
def short_date(value) -> str:
    return _format_helper(value, short_date_format)


@register.filter
def short_datetime(value) -> str:
    return _format_helper(value, short_datetime_format)


@register.filter
def long_date(value) -> str:
    return _format_helper(value, long_date_format)


@register.filter
def long_datetime(value) -> str:
    return _format_helper(value, long_datetime_format)


@register.filter
def only_time(value) -> str:
    return _format_helper(value, time_format)


@register.filter
def iso_date(value) -> str:
    return _format_helper(value, iso_date_format)


@register.filter
def iso_datetime(value) -> str:
    return _format_helper(value, iso_datetime_format)
