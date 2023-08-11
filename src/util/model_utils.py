from django.db import models


def update_if_different(obj: models.Model, **fields) -> bool:
    """
    :return: Whether ``obj`` was updated and saved.
    """
    changed = False
    for field_name, new_value in fields.items():
        if new_value != getattr(obj, field_name, None):
            setattr(obj, field_name, new_value)
            changed = True
    if changed:
        obj.save()
    return changed
