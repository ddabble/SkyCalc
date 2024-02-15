from abc import ABC
from typing import override

from django import forms

from item.formfields import ItemChoiceFieldMixin
from minion.models import MinionItem


class MinionItemChoiceFieldMixin(ItemChoiceFieldMixin, ABC):

    @override
    def get_item_text(self, obj: MinionItem, suffix: str):
        return super().get_item_text(obj.item_ptr, suffix)


class MinionItemChoiceField(MinionItemChoiceFieldMixin, forms.ModelChoiceField):
    pass


class MinionItemMultipleChoiceField(MinionItemChoiceFieldMixin, forms.ModelMultipleChoiceField):
    pass
