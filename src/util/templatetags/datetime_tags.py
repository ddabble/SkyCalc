from collections.abc import Callable
from datetime import datetime
from typing import Any

from django import template
from django.template.defaultfilters import date as date_filter
from django.utils import timezone

from ..datetime_utils import (
    attempt_as_local, iso_date_format, iso_datetime_format, long_date_format, long_datetime_format, short_date_format,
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


@register.filter(expects_localtime=True)
def year_wise_short_datetime(value) -> str:
    return _format_year_wise_datetime(value, "M d, H:i", "M d, Y, H:i")


@register.filter(expects_localtime=True)
def year_wise_long_datetime(value) -> str:
    return _format_year_wise_datetime(value, "N j, H:i", "N j, Y, H:i")


# Code based on https://github.com/MAKENTNU/web/blob/main/src/util/templatetags/datetime_tags.py#L109-L113
def _format_year_wise_datetime(value, same_year_format: str, different_year_format: str) -> str:
    value = attempt_as_local(value)
    datetime_format = None
    if isinstance(value, datetime):
        datetime_format = same_year_format if value.year == timezone.localdate().year else different_year_format
    return date_filter(value, datetime_format)
