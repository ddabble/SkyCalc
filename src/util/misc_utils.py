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


def format_num_str(num: int | float, *, multiplication_suffix=True) -> str:
    num_str = standard_format_number(num)
    return f"{num_str} ×" if multiplication_suffix else num_str


def arithmetic_series(a_1: int, a_n: int, n: int) -> int:
    """See https://en.wikipedia.org/wiki/Arithmetic_progression#Sum."""
    return n * (a_1 + a_n) // 2


def zigzag_index_of_an_infinite_grid(x: int, y: int) -> int:
    """
    ``x`` and ``y`` are 0-based indices of a grid cell, with the origin in the top left corner.

    Returns an index from a 1-dimensional version of an infinite grid.
    The indexing starts at 0 in the grid's top left corner, and continues at the beginning of the next diagonal
    -- from the top right of each diagonal to the bottom left.
    Following is an illustration of the first 6 "zigzag-indices" of an infinite grid:
    ::
        0 1 3 ...
        2 4 ...
        5 ...
        ...
    """
    right_shifted_x = x + y
    partly_shifted_index = arithmetic_series(0, right_shifted_x, right_shifted_x + 1)
    down_shifted_index = partly_shifted_index + y
    return down_shifted_index


def zigzag_index_of_grid(x: int, y: int, *, num_cols: int, num_rows: int) -> int:
    """
    ``x`` and ``y`` are 0-based indices of a grid cell, with the origin in the top left corner.

    Returns an index from a 1-dimensional version of a grid with ``num_cols`` columns and ``num_rows`` rows.
    The indexing starts at 0 in the grid's top left corner, and continues at the beginning of the next diagonal
    -- from the top right of each diagonal to the bottom left.
    Following is an illustration of the "zigzag-indices" of a 4 x 3 grid:
    ::
        0  1  3  6
        2  4  7  9
        5  8 10 11
    """
    unbounded_zigzag_index = zigzag_index_of_an_infinite_grid(x, y)
    # Index of one of the grid's diagonals; see
    # https://media.geeksforgeeks.org/wp-content/uploads/20200716201927/matrix.png for an illustration
    diagonal_index = x + y
    zigzag_index = unbounded_zigzag_index
    if diagonal_index > num_rows:
        n_th_invalid_diagonal = diagonal_index - num_rows
        zigzag_index -= zigzag_index_of_an_infinite_grid(n_th_invalid_diagonal, 0)
    if diagonal_index > (num_cols - 1):
        n_th_invalid_diagonal = diagonal_index - (num_cols - 1)
        zigzag_index -= zigzag_index_of_an_infinite_grid(n_th_invalid_diagonal, 0)
    return zigzag_index
