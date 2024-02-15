from abc import ABC, abstractmethod
from datetime import date, datetime
from enum import Enum
from typing import Final, TYPE_CHECKING, override

import django.forms as forms
from django.conf import settings
from django.utils.translation import gettext_lazy as _
from js_asset import JS

from util.templatetags.datetime_tags import iso_localdate, iso_localtime
from util.widget_utils import (
    ChoiceWidgetContextInsertionMixin, SelectWithDataAttrsMixin, WidgetABC, WidgetContextInsertionMixin,
)


# TODO: update link
# Code based on
# https://github.com/MAKENTNU/web/blob/a90ac79f5756721c9a3864658a87fa62633dbc6c/src/web/widgets.py#L17-L25
class SemanticCalendarMixin(WidgetContextInsertionMixin, WidgetABC):
    js_setting_name__to__field_name = {
        'startMode': 'start_mode',
    }

    @override
    def __init__(self, *args, start_mode: str, **kwargs):
        """
        The arguments are names of
        `settings of Fomantic-UI's calendar <https://fomantic-ui.com/modules/calendar.html#/settings>`_.
        """
        super().__init__(*args, **kwargs)
        self.start_mode = start_mode


# TODO: update link
# Code based on
# https://github.com/MAKENTNU/web/blob/a90ac79f5756721c9a3864658a87fa62633dbc6c/src/web/widgets.py#L28-L38
class SemanticTimeInput(SemanticCalendarMixin, forms.TimeInput):
    template_name = 'SkyCalc/forms/widgets/semantic_time.html'

    class Media:
        js = (
            JS('SkyCalc/js/forms/widgets/semantic_time.js', attrs={'defer': True}),
        )

    @override
    def __init__(self, *args, start_mode='hour', **kwargs):
        """
        The arguments are names of
        `settings of Fomantic-UI's calendar <https://fomantic-ui.com/modules/calendar.html#/settings>`_.
        """
        super().__init__(*args, start_mode=start_mode, **kwargs)


# TODO: update link
# Code based on
# https://github.com/MAKENTNU/web/blob/a90ac79f5756721c9a3864658a87fa62633dbc6c/src/web/widgets.py#L41-L92
class SemanticDateCalendarMixin(SemanticCalendarMixin, WidgetABC):
    template_name = 'SkyCalc/forms/widgets/semantic_date.html'

    field_names_for_widget_context = SemanticCalendarMixin.field_names_for_widget_context + (
        'default_to_now', 'now_value',
    )
    js_setting_name__to__field_name = {
        'calendarSettings': {
            **SemanticCalendarMixin.js_setting_name__to__field_name,
            'type': 'calendar_type',
            'minDate': 'min_date',
            'maxDate': 'max_date',
            'minTimeGap': 'min_time_gap',
            'showWeekNumbers': 'show_week_numbers',
        },
        'startCalendarName': 'start_calendar_name',
        'endCalendarName': 'end_calendar_name',
    }

    calendar_type = 'date'

    @property
    @abstractmethod
    def now_value(self) -> str: ...

    class Media:
        js = (
            JS('SkyCalc/js/forms/widgets/semantic_date.js', attrs={'defer': True}),
        )

    @override
    def __init__(self, *args,
                 default_to_now=True,
                 start_calendar_name: str = None,
                 end_calendar_name: str = None,
                 min_date: date | datetime = None,
                 max_date: date | datetime = None,
                 min_time_gap=5,
                 start_mode='day',
                 show_week_numbers=False,
                 **kwargs):
        """
        Most of the arguments are names of
        `settings of Fomantic-UI's calendar <https://fomantic-ui.com/modules/calendar.html#/settings>`_.
        """
        super().__init__(*args, start_mode=start_mode, **kwargs)
        self.default_to_now = default_to_now
        self.start_calendar_name = start_calendar_name
        self.end_calendar_name = end_calendar_name
        self.min_date = min_date
        self.max_date = max_date
        self.min_time_gap = min_time_gap
        self.show_week_numbers = show_week_numbers


# TODO: update link
# Code based on
# https://github.com/MAKENTNU/web/blob/a90ac79f5756721c9a3864658a87fa62633dbc6c/src/web/widgets.py#L95-L99
class SemanticDateInput(SemanticDateCalendarMixin, forms.DateInput):

    @property
    @override
    def now_value(self) -> str:
        return iso_localdate()


# TODO: update link
# Code based on
# https://github.com/MAKENTNU/web/blob/a90ac79f5756721c9a3864658a87fa62633dbc6c/src/web/widgets.py#L102-L107
class SemanticDateTimeInput(SemanticDateCalendarMixin, forms.DateTimeInput):
    calendar_type = 'datetime'

    @property
    @override
    def now_value(self) -> str:
        return iso_localtime()


# TODO: update link
# Code based on
# https://github.com/MAKENTNU/web/blob/a90ac79f5756721c9a3864658a87fa62633dbc6c/src/web/widgets.py#L110-L127
class SemanticSelectionDropdownBase(ChoiceWidgetContextInsertionMixin, forms.Select, WidgetABC):
    template_name = 'SkyCalc/forms/widgets/semantic_select.html'

    extra_classes = ''
    rendered_value: str | None  # This will be set dynamically in `get_context()` below
    field_names_for_widget_context = ChoiceWidgetContextInsertionMixin.field_names_for_widget_context + (
        'extra_classes', 'rendered_value',
    )

    class Media:
        js = (
            JS('SkyCalc/js/forms/widgets/semantic_select.js', attrs={'defer': True}),
        )

    @override
    def get_context(self, name, value, attrs):
        self.rendered_value = self.format_rendered_value(value)
        return super().get_context(name, value, attrs)

    @abstractmethod
    def format_rendered_value(self, value) -> str | None: ...


# TODO: update link
# Code based on
# https://github.com/MAKENTNU/web/blob/a90ac79f5756721c9a3864658a87fa62633dbc6c/src/web/widgets.py#L130-L139
class SemanticSelect(SelectWithDataAttrsMixin, SemanticSelectionDropdownBase):

    @override
    def format_rendered_value(self, value) -> str | None:
        formatted_value: list = super().format_value(value)
        assert isinstance(formatted_value, list)
        if not formatted_value:
            return None
        # This widget class is not designed for allowing multiple values (in contrast to `SemanticSelectMultiple`)
        assert len(formatted_value) == 1
        return formatted_value[0]


if TYPE_CHECKING:
    SemanticSelectTypeHint = SemanticSelect
else:
    SemanticSelectTypeHint = object


# TODO: update link
# Code based on
# https://github.com/MAKENTNU/web/blob/a90ac79f5756721c9a3864658a87fa62633dbc6c/src/web/widgets.py#L142-L168
class SemanticSearchableSelectMixin(SemanticSelectTypeHint):
    extra_classes = 'search'
    js_setting_name__to__field_name = SemanticSelectionDropdownBase.js_setting_name__to__field_name | {
        'minCharacters': 'min_characters',
        'selectOnKeydown': 'select_on_keydown',
        'forceSelection': 'force_selection',
        'ignoreDiacritics': 'ignore_diacritics',
    }
    """
    See
    `the settings of Fomantic-UI's dropdown <https://fomantic-ui.com/modules/dropdown.html#frequently-used-settings>`_.
    """

    default_empty_label = _("Choose value")

    @override
    def __init__(self, *args,
                 min_characters=0,
                 select_on_keydown=True,
                 force_selection=False,
                 ignore_diacritics=True,
                 **kwargs):
        """
        Most of the arguments are names of `settings of Fomantic-UI's dropdown
        <https://fomantic-ui.com/modules/dropdown.html#frequently-used-settings>`_.
        """
        super().__init__(*args, **kwargs)
        self.min_characters = min_characters
        self.select_on_keydown = select_on_keydown
        self.force_selection = force_selection
        self.ignore_diacritics = ignore_diacritics


class SemanticSearchableSelect(SemanticSearchableSelectMixin, SemanticSelect):
    pass


if TYPE_CHECKING:
    class SemanticSelectMultipleMixinTypeHint(SelectWithDataAttrsMixin, forms.SelectMultiple,
                                              SemanticSelectionDropdownBase, ABC):
        pass
else:
    SemanticSelectMultipleMixinTypeHint = object


# TODO: update link
# Code based on
# https://github.com/MAKENTNU/web/blob/a90ac79f5756721c9a3864658a87fa62633dbc6c/src/web/widgets.py#L171-L199
class SemanticSelectMultipleMixin(SemanticSelectMultipleMixinTypeHint):
    DELIMITER: Final = ','

    extra_classes = 'fluid multiple'
    field_names_for_widget_context = SemanticSelectionDropdownBase.field_names_for_widget_context + ('DELIMITER',)
    js_setting_name__to__field_name = SemanticSelectionDropdownBase.js_setting_name__to__field_name | {
        'delimiter': 'DELIMITER',
    }

    default_empty_label = _("Choose values")

    @override
    def format_rendered_value(self, value) -> str | None:
        formatted_value: list = super().format_value(value)
        assert isinstance(formatted_value, list)
        if not formatted_value:
            return None

        return self.DELIMITER.join(formatted_value)

    @override
    def value_from_datadict(self, data, files, name):
        value = data.get(name)
        if not value:
            return []
        elif isinstance(value, str):
            # When using an <input> tag (in the template), multiple values will be concatenated using the set delimiter
            # (see https://fomantic-ui.com/modules/dropdown.html#multiple-select-settings)
            return value.split(self.DELIMITER)
        else:
            return super().value_from_datadict(data, files, name)


class SemanticSelectMultiple(SemanticSelectMultipleMixin, SelectWithDataAttrsMixin, forms.SelectMultiple,
                             SemanticSelectionDropdownBase):
    pass


class SemanticSearchableSelectMultiple(SemanticSelectMultipleMixin, SemanticSearchableSelectMixin,
                                       SelectWithDataAttrsMixin, forms.SelectMultiple, SemanticSelectionDropdownBase):
    extra_classes = f"{SemanticSearchableSelectMixin.extra_classes} {SemanticSelectMultipleMixin.extra_classes}"
    js_setting_name__to__field_name = {
        **SemanticSearchableSelectMixin.js_setting_name__to__field_name,
        **SemanticSelectMultipleMixin.js_setting_name__to__field_name,
    }


# TODO: update link
# Code based on
# https://github.com/MAKENTNU/web/blob/a90ac79f5756721c9a3864658a87fa62633dbc6c/src/web/widgets.py#L202-L227
class SemanticImageFileInput(WidgetContextInsertionMixin, forms.ClearableFileInput):
    FILE_MAX_SIZE: Final = settings.FILE_MAX_SIZE

    template_name = 'SkyCalc/forms/widgets/semantic_image_file.html'
    initial_text = _("Current image")

    field_names_for_widget_context = ('clearable', 'FILE_MAX_SIZE')
    js_setting_name__to__field_name = {
        'fileMaxSize': 'FILE_MAX_SIZE',
    }

    @override
    def __init__(self, *args, clearable: bool = False, **kwargs):
        super().__init__(*args, **kwargs)
        self._clearable = clearable

    @property
    def clearable(self) -> bool:
        return self._clearable and not self.is_required

    class Media:
        css = {
            'all': ('SkyCalc/css/forms/widgets/semantic_image_file.css',),
        }
        js = (
            JS('SkyCalc/js/forms/widgets/semantic_image_file.js', attrs={'defer': True}),
        )


class Direction(Enum):
    HORIZONTAL = 'H'
    VERTICAL = 'V'


# TODO: update link
# Code based on
# https://github.com/MAKENTNU/web/blob/a90ac79f5756721c9a3864658a87fa62633dbc6c/src/web/widgets.py#L235-L282
class DirectionalCheckboxSelectMultiple(forms.CheckboxSelectMultiple):
    # The values go from 2 to 16, to match Fomantic-UI's CSS classes
    NUMBERS_TO_WORDS: Final = {
        2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine",
        10: "ten", 11: "eleven", 12: "twelve", 13: "thirteen", 14: "fourteen", 15: "fifteen", 16: "sixteen",
    }

    template_name = 'SkyCalc/forms/widgets/directional_checkbox_select.html'
    option_template_name = 'SkyCalc/forms/widgets/directional_checkbox_option.html'

    @override
    def __init__(self, direction: Direction, *args, container_classes=None, option_classes=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.direction = direction
        self.container_classes = container_classes
        self.option_classes = option_classes

    def get_container_classes(self) -> str:
        if self.container_classes:
            return self.container_classes
        else:
            match self.direction:
                case Direction.HORIZONTAL:
                    return f"{self.NUMBERS_TO_WORDS.get(len(self.choices), "")} fields"
                case Direction.VERTICAL:
                    return "list"
        return ""

    def get_option_classes(self) -> str:
        if self.option_classes:
            return self.option_classes
        else:
            match self.direction:
                case Direction.HORIZONTAL:
                    return "field"
                case Direction.VERTICAL:
                    return "item"
        return ""

    @override
    def get_context(self, *args, **kwargs):
        context = super().get_context(*args, **kwargs)
        context['widget']['container_classes'] = self.get_container_classes()
        return context

    @override
    def create_option(self, *args, **kwargs):
        options = super().create_option(*args, **kwargs)
        options['option_classes'] = self.get_option_classes()
        options['is_vertical'] = self.direction == Direction.VERTICAL
        return options
