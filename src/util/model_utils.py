from typing import NoReturn, override

from django.db import models


class ModelInstanceDescriptor:

    def __init__(self, **kwargs):
        self.kwargs = kwargs

    def __get__(self, instance, owner: type[models.Model]):
        return owner.objects.get(**self.kwargs)

    def __set__(self, instance, value) -> NoReturn:
        raise NotImplementedError


class CachedModelInstanceDescriptor(ModelInstanceDescriptor):
    cached_model_instance: models.Model = None

    @override
    def __get__(self, instance, owner: type[models.Model]):
        if not self.cached_model_instance:
            self.cached_model_instance = super().__get__(instance, owner)
        return self.cached_model_instance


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
