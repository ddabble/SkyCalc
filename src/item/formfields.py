from abc import ABC
from typing import TYPE_CHECKING

from django import forms

from .models import Item
from .templatetags.item_tags import item_text

if TYPE_CHECKING:
    ModelChoiceFieldTypeHint = forms.ModelChoiceField
else:
    ModelChoiceFieldTypeHint = object


class ItemChoiceFieldMixin(ABC, ModelChoiceFieldTypeHint):

    def label_from_instance(self, obj: Item):
        return item_text(obj)


class ItemChoiceField(ItemChoiceFieldMixin, forms.ModelChoiceField):
    pass


class ItemMultipleChoiceField(ItemChoiceFieldMixin, forms.ModelMultipleChoiceField):
    pass
