from collections.abc import Iterable
from copy import copy
from itertools import chain, combinations
from math import floor, log10
from operator import attrgetter
from typing import TypeVar

from django.template.defaultfilters import floatformat


T = TypeVar('T')


def get_attrs(obj, attr_names: list[str], *, none_if_error=False) -> tuple:
    """
    Does the same as :class:`operator.attrgetter`, but allows nonexistent attributes if ``none_if_error`` is ``True``
    by returning ``None`` for each nonexistent attribute.
    """
    if none_if_error:
        attrs = []
        for attr_name in attr_names:
            # noinspection PyBroadException
            try:
                attr_value = attrgetter(attr_name)(obj)
            except Exception:
                attr_value = None
            attrs.append(attr_value)

        return tuple(attrs)
    else:
        return attrgetter(*attr_names)(obj)


def set_attrs(obj, **attrs) -> None:
    for name, value in attrs.items():
        setattr(obj, name, value)


def copy_with_attrs(obj: T, **attrs) -> T:
    copied_obj = copy(obj)
    set_attrs(copied_obj, **attrs)
    return copied_obj


# Code based on https://docs.python.org/3/library/itertools.html#itertools-recipes
def powerset(iterable: Iterable[T]) -> tuple[tuple[T, ...], ...]:
    """
    ``powerset([1,2,3])`` --> ``() (1,) (2,) (3,) (1,2) (1,3) (2,3) (1,2,3)``
    """
    s = list(iterable)
    powerset_generator = chain.from_iterable(combinations(s, r) for r in range(len(s) + 1))
    return tuple(powerset_generator)


def standard_format_number(num: int | float) -> str:
    if 0 < abs(num) < 1:
        magnitude = floor(log10(num))
        num_decimal_zeros = -magnitude - 1
        significant_digits_displayed = 3
        return floatformat(num, num_decimal_zeros + significant_digits_displayed).rstrip("0")

    return floatformat(num, "-1g")


def format_num_str(num: int | float) -> str:
    return f"{standard_format_number(num)} ×"
