from abc import ABC

from django import forms

from item.formfields import ItemChoiceFieldMixin
from item.templatetags.item_tags import item_text
from minion.models import MinionItem


class MinionItemChoiceFieldMixin(ItemChoiceFieldMixin, ABC):

    def label_from_instance(self, obj: MinionItem):
        return item_text(obj.item_ptr)


class MinionItemChoiceField(MinionItemChoiceFieldMixin, forms.ModelChoiceField):
    pass


class MinionItemMultipleChoiceField(MinionItemChoiceFieldMixin, forms.ModelMultipleChoiceField):
    pass
