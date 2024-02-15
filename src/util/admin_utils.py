from collections.abc import Callable
from typing import ClassVar, Final, TYPE_CHECKING, override

from django.contrib import admin
from django.contrib.admin import ModelAdmin
from django.contrib.admin.widgets import ForeignKeyRawIdWidget
from django.db.models import Model, QuerySet
from django.urls import reverse
from django.utils.safestring import SafeString

from .templatetags.html_tags import anchor_tag

if TYPE_CHECKING:
    ModelAdminTypeHint = ModelAdmin
else:
    ModelAdminTypeHint = object


def url_to_admin_change_form(obj: Model) -> str:
    return reverse(
        f'admin:{obj._meta.app_label}_{obj._meta.model_name}_change', args=[obj.pk]
    )


# Code based on
# https://github.com/MAKENTNU/web/blob/a90ac79f5756721c9a3864658a87fa62633dbc6c/src/util/admin_utils.py#L21-L30
def link_to_admin_change_form(obj: Model, *, text=None, should_open_new_tab=True, classes: str = None) -> SafeString:
    """
    Constructs a string consisting of an ``<a>`` tag which links to the Django admin change form of ``obj``.

    The tag's text is set to ``text``, or ``obj`` if not given.
    If ``should_open_new_tab`` is ``True``, the link is opened in a new tab or window when clicked.
    """
    url = url_to_admin_change_form(obj)
    return anchor_tag(url, text or obj, target_blank=should_open_new_tab, classes=classes)


# Code based on
# https://github.com/MAKENTNU/web/blob/a90ac79f5756721c9a3864658a87fa62633dbc6c/src/util/admin_utils.py#L101-L126
class YesNoListFilter(admin.SimpleListFilter):
    YES: Final = 1
    NO: Final = 0

    title: str
    # Parameter for the filter that will be used in the URL query
    parameter_name: str

    get_filter_func: ClassVar[Callable[[], Callable[[QuerySet, bool], QuerySet]]]

    @override
    def lookups(self, request, model_admin):
        return (
            (self.YES, "Yes"),
            (self.NO, "No"),
        )

    @override
    def queryset(self, request, queryset):
        try:
            value = int(self.value())
        except (TypeError, ValueError):
            return None

        if value not in {self.YES, self.NO}:
            return None

        return self.get_filter_func()(queryset, bool(value))


# Code based on
# https://github.com/MAKENTNU/web/blob/a90ac79f5756721c9a3864658a87fa62633dbc6c/src/util/admin_utils.py#L130-L140
def list_filter_factory(title: str, parameter_name: str,
                        filter_func: Callable[[QuerySet, bool], QuerySet]) -> type[YesNoListFilter]:
    new_class_name = f"{parameter_name.title().replace('_', '')}ListFilter"
    new_class_members = {
        'title': title,
        'parameter_name': parameter_name,
        # Can't pass `filter_func` directly, as calling it from the new class (`self.filter_func()`)
        # will pass an extra `self` argument
        'get_filter_func': lambda _self: filter_func,
    }
    new_class = type(new_class_name, (YesNoListFilter,), new_class_members)
    return new_class


# Code based on
# https://github.com/MAKENTNU/web/blob/a90ac79f5756721c9a3864658a87fa62633dbc6c/src/util/admin_utils.py#L144-L160
class LabelFreeRawIdWidgetAdminMixin(ModelAdminTypeHint):
    """
    Extending this class can help reducing the number of database queriees done by Django's ``ForeignKeyRawIdWidget``,
    if the ``__str__()`` method of the admin class' model uses values from related fields.
    """

    @override
    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name not in self.raw_id_fields:
            return super().formfield_for_foreignkey(db_field, request, **kwargs)

        class LabelFreeRawIdWidget(ForeignKeyRawIdWidget):

            @override
            def label_and_url_for_value(self, value):
                return "", ""

        kwargs['widget'] = LabelFreeRawIdWidget(db_field.remote_field, self.admin_site, using=kwargs.get('using'))
        return db_field.formfield(**kwargs)
