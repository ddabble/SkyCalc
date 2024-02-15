from typing import override

from django import forms


class CodeTextarea(forms.Textarea):

    @override
    def __init__(self, attrs=None):
        default_attrs = {
            # This CSS variable is part of Django's bundled `base.css` for the admin site
            'style': "font-family: var(--font-family-monospace);",
        }
        if attrs:
            default_attrs.update(attrs)
        super().__init__(default_attrs)
