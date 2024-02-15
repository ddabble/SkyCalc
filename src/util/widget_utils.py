from abc import ABCMeta
from collections.abc import Callable
from typing import Any, TYPE_CHECKING, override

from django.forms import MediaDefiningClass
from django.forms.widgets import ChoiceWidget, Widget

if TYPE_CHECKING:
    WidgetTypeHint = Widget
    ChoiceWidgetTypeHint = ChoiceWidget
else:
    WidgetTypeHint = object
    ChoiceWidgetTypeHint = object


class WidgetABCMetaclass(MediaDefiningClass, ABCMeta):
    """This class combines the metaclasses of :class:`django.forms.Widget` and :class:`abc.ABC`."""


class WidgetABC(metaclass=WidgetABCMetaclass):
    """Use this class for creating abstract (:class:`abc.ABC`) widgets."""


# TODO: update link
# Code based on
# https://github.com/MAKENTNU/web/blob/a90ac79f5756721c9a3864658a87fa62633dbc6c/src/util/widget_utils.py#L24-L58
class WidgetContextInsertionMixin(WidgetTypeHint):
    """A convenience mixin for inserting fields into the widget's context."""
    field_names_for_widget_context: tuple[str, ...] = ()

    js_setting_name__to__field_name: dict[str, str | dict[str, str]] = {}
    """
    Setting this adds a ``js_settings`` variable to the widget context, which can then be inserted in the template with
    the ``json_script`` filter to provide settings/values that can be used in a separate JS file.

    Each value of the dict can either be a string (meaning field names) or another dict, whose keys and values
    are interpreted in the same way. These subdicts cannot have additional dicts as values.
    """

    @override
    def get_context(self, *args, **kwargs):
        context = super().get_context(*args, **kwargs)
        widget_context = context['widget']

        for field_name in self.field_names_for_widget_context:
            widget_context[field_name] = getattr(self, field_name)

        if self.js_setting_name__to__field_name:
            js_settings = {}
            for js_setting_name, field_name_or_dict in self.js_setting_name__to__field_name.items():
                if isinstance(field_name_or_dict, dict):
                    # Only check whether the value is a dict for the top-level key-value pairs,
                    # as explained in the docstring of `js_setting_name__to__field_name
                    js_settings[js_setting_name] = {
                        inner_js_setting_name: getattr(self, field_name)
                        for inner_js_setting_name, field_name in field_name_or_dict.items()
                    }
                else:
                    js_settings[js_setting_name] = getattr(self, field_name_or_dict)
            widget_context['js_settings'] = js_settings

        return context


# TODO: update link
# Code based on
# https://github.com/MAKENTNU/web/blob/a90ac79f5756721c9a3864658a87fa62633dbc6c/src/util/widget_utils.py#L61-L87
class ChoiceWidgetContextInsertionMixin(WidgetContextInsertionMixin, ChoiceWidgetTypeHint):
    """
    Provides the same convenience as :class:`WidgetContextInsertionMixin`,
    in addition to accepting commonly used arguments for use with :class:`django.forms.widgets.ChoiceWidget`.
    """
    field_names_for_widget_context = ('clearable', 'empty_label')

    default_empty_label = None

    @override
    def __init__(self, *args, clearable=False, empty_label: str = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.clearable = clearable
        self.empty_label = empty_label

    @override
    def get_context(self, *args, **kwargs):
        context = super().get_context(*args, **kwargs)
        widget_context = context['widget']

        if widget_context['empty_label'] is None:
            # `empty_label` might have been set on the form field, so try to use that
            try:
                empty_label = self.choices.field.empty_label
            except AttributeError:
                empty_label = None
            widget_context['empty_label'] = empty_label if empty_label is not None else self.default_empty_label

        return context


# TODO: update link
# Code based on
# https://github.com/MAKENTNU/web/blob/a90ac79f5756721c9a3864658a87fa62633dbc6c/src/util/widget_utils.py#L90-L125
class SelectWithDataAttrsMixin(ChoiceWidgetTypeHint):
    """
    A mixin class for widgets inheriting from :class:`django.forms.widgets.ChoiceWidget`
    (which e.g. :class:`django.forms.Select` and :class:`django.forms.SelectMultiple` inherit from),
    which allows adding data attributes to each option of the widget's generated ``<select>`` tag.
    """

    @override
    def __init__(self, *args, attr_name_to_attr_value_getter: dict[str, Callable[[Any], Any]] = None, **kwargs):
        """
        :param attr_name_to_attr_value_getter: A dictionary that maps from the name of the data attribute to add,
               to a function that accepts the option's value and returns the value of the data attribute.
               If the function returns ``None``, the data attribute will not be added.
        """
        super().__init__(*args, **kwargs)

        if attr_name_to_attr_value_getter:
            self.attr_name_to_attr_value_getter = attr_name_to_attr_value_getter
            self._create_option_override_func = self._create_option_with_data_attrs
        else:
            self._create_option_override_func = super().create_option

    @override
    def create_option(self, name, value, *args, **kwargs):
        # This method is called for every single widget choice, so calling `_create_option_override_func`
        # instead of checking `attr_name_to_attr_value_getter` (like in `__init__()`) every iteration, for performance
        return self._create_option_override_func(name, value, *args, **kwargs)

    def _create_option_with_data_attrs(self, name, value, *args, **kwargs):
        option_dict = super().create_option(name, value, *args, **kwargs)
        option_attrs = option_dict['attrs']

        for attr_name, attr_value_getter in self.attr_name_to_attr_value_getter.items():
            attr_value = attr_value_getter(value)
            if attr_value is not None:
                option_attrs[f'data-{attr_name}'] = attr_value

        return option_dict
