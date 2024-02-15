from abc import ABC
from collections.abc import Callable
from typing import TYPE_CHECKING, override

from django import forms

from .models import Item
from .templatetags.item_tags import item_text

if TYPE_CHECKING:
    ModelChoiceFieldTypeHint = forms.ModelChoiceField
else:
    ModelChoiceFieldTypeHint = object


class ItemChoiceFieldMixin(ABC, ModelChoiceFieldTypeHint):

    @override
    def __init__(self, *args, label_suffix_for_instance: Callable[[Item], str] = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.label_suffix_for_instance = label_suffix_for_instance or (lambda obj: "")

    @override
    def label_from_instance(self, obj: Item):
        return self.get_item_text(obj, self.label_suffix_for_instance(obj))

    def get_item_text(self, obj: Item, suffix: str):
        return item_text(obj, popup_link=False, text_suffix=suffix)


class ItemChoiceField(ItemChoiceFieldMixin, forms.ModelChoiceField):
    pass


class ItemMultipleChoiceField(ItemChoiceFieldMixin, forms.ModelMultipleChoiceField):
    pass
