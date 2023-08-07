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
