from django import forms

from .models import Item
from .widgets import CodeTextarea


class ItemForm(forms.ModelForm):
    class Meta:
        model = Item
        fields = '__all__'
        widgets = {
            'extra_data': CodeTextarea,
        }
