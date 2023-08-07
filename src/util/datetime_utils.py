from datetime import datetime, timedelta

from django.utils import timesince as timesince_module
from django.utils.timesince import timesince
from django.utils.translation import ngettext_lazy


_ARBITRARY_DATETIME = datetime(2000, 1, 1)

# Monkey-patch in seconds as a unit smaller than the existing minutes
timesince_module.TIME_STRINGS['second'] = ngettext_lazy("%(num)d second", "%(num)d seconds", "num")
timesince_module.TIME_STRINGS_KEYS.append('second')
timesince_module.TIME_CHUNKS.append(1)


def verbosify_duration(duration: timedelta, *, depth=2) -> str:
    return timesince(_ARBITRARY_DATETIME - duration, now=_ARBITRARY_DATETIME, depth=depth)
