from datetime import datetime, timedelta
from typing import Final, TypeVar

from django.utils import timesince as timesince_module, timezone
from django.utils.formats import date_format
from django.utils.timesince import timesince
from django.utils.translation import ngettext_lazy


T = TypeVar('T')

DEFAULT_TIMEZONE: Final = timezone.get_default_timezone()

_ARBITRARY_DATETIME: Final = datetime(2000, 1, 1)

# Monkey-patch in seconds as a unit smaller than the existing minutes
timesince_module.TIME_STRINGS['second'] = ngettext_lazy("%(num)d second", "%(num)d seconds", "num")
timesince_module.TIME_STRINGS_KEYS.append('second')
timesince_module.TIME_CHUNKS.append(1)


# Code based on
# https://github.com/MAKENTNU/web/blob/a90ac79f5756721c9a3864658a87fa62633dbc6c/src/util/locale_utils.py#L37-L46
def attempt_as_local(value: T) -> datetime | T:
    if (isinstance(value, datetime)
            # Each timezone has its own `tzinfo` subclass
            and type(value.tzinfo) is not type(DEFAULT_TIMEZONE)):
        try:
            value = value.astimezone(DEFAULT_TIMEZONE)
        except OSError:
            # `value` is probably either too low (Unix epoch or before)
            # or too high (around year 3000 or higher, it seems)
            pass
    return value


def _date_format(value, format_) -> str:
    value = attempt_as_local(value)
    return date_format(value, format_)


def short_date_format(value) -> str:
    return _date_format(value, 'SHORT_DATE_FORMAT')


def short_datetime_format(value) -> str:
    return _date_format(value, 'SHORT_DATETIME_FORMAT')


def long_date_format(value) -> str:
    return _date_format(value, 'DATE_FORMAT')


def long_datetime_format(value) -> str:
    return _date_format(value, 'DATETIME_FORMAT')


def time_format(value) -> str:
    return _date_format(value, 'TIME_FORMAT')


def iso_date_format(value) -> str:
    if isinstance(value, datetime):
        value = attempt_as_local(value).date()
    return value.isoformat()


def iso_datetime_format(value) -> str:
    value = attempt_as_local(value)
    return value.isoformat()


def verbosify_duration(duration: timedelta, *, depth=2) -> str:
    return timesince(_ARBITRARY_DATETIME - duration, now=_ARBITRARY_DATETIME, depth=depth)
