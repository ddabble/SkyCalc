import re
from functools import wraps
from typing import Final

from django.utils.safestring import SafeData, mark_safe


MULTIPLE_CONSECUTIVE_WHITESPACE_CHARS: Final = re.compile(r"\s{2,}")


def clean_whitespace(func):
    """
    Decorator for tags and filters that cleans the whitespace inside the return value before actually returning it.
    See the implementation for details.
    """

    @wraps(func)
    def inner(*args, **kwargs):
        result = func(*args, **kwargs)

        cleaned_result = str(result).strip().replace("\n", "")
        cleaned_result = MULTIPLE_CONSECUTIVE_WHITESPACE_CHARS.sub(" ", cleaned_result)

        if isinstance(result, SafeData):
            cleaned_result = mark_safe(cleaned_result)
        return cleaned_result

    return inner
