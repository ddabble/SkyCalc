from operator import attrgetter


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


def standard_format_number(num: int | float) -> str:
    if isinstance(num, float):
        if num >= 1:
            return f"{num:g}"
        else:
            return f"{num:.15f}".rstrip("0")
    return str(num)


def format_num_str(num: int | float) -> str:
    return f"{standard_format_number(num)}x"
