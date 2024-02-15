from abc import ABC
from http import HTTPStatus
from typing import Any, TYPE_CHECKING, TypeVar, override

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.forms import Form
from django.forms.utils import ErrorDict, ErrorList
from django.http import JsonResponse
from django.utils.html import escape
from django.utils.safestring import mark_safe
from django.views import View
from django.views.generic import TemplateView

if TYPE_CHECKING:
    TemplateViewTypeHint = TemplateView
    ViewTypeHint = View
else:
    TemplateViewTypeHint = object
    ViewTypeHint = object

FormT = TypeVar('FormT', bound=Form)


# TODO: update link
# Code based on
# https://github.com/MAKENTNU/web/blob/a90ac79f5756721c9a3864658a87fa62633dbc6c/src/util/view_utils.py#L36-L103
class QueryParameterFormMixin(ABC, TemplateViewTypeHint):
    """
    Provides functionality for validating query parameters through a form.

    The query parameter form (whose type is set through ``query_param_form_class`` or ``get_query_param_form_class()``)
    is always validated on every ``GET`` request.
    This implies that if any of the form fields are ``required``, they must be present among the query parameters;
    in other words, if the URL doesn't contain any query parameters, the request will be denied.
    """
    query_param_form_class: type[FormT]

    query_param_form: FormT = None
    """An instance of ``query_param_form_class``."""

    query_params: dict = None
    """
    This will be a ``dict`` in inheriting views' ``get()``, as long as ``get_query_param_form()`` returns a form.
    (If the form contains errors, ``get()`` won't be called.)
    """

    ignore_params_not_on_form = False
    """
    If ``False``, responds with an error code if any of the request's query parameter fields is not defined
    on the form class.
    """

    _query_param_errors: dict = None

    @override
    def get(self, request, *args, **kwargs):
        # This check allows inheriting views to potentially call `validate_query_params()` before this method is called,
        # without having to repeat the same validation
        if self._query_param_errors is None:
            self.validate_query_params()

        if self._query_param_errors is None:
            # The form validation logic was skipped, so have to return the default implementation
            return super().get(request, *args, **kwargs)

        if self._query_param_errors:
            return self.query_param_form_invalid()
        else:
            return self.query_param_form_valid(*args, **kwargs)

    def validate_query_params(self) -> None:
        form: FormT = self.get_query_param_form()
        self.query_param_form = form
        if not form:
            return

        errors = {}
        if not form.is_valid():
            errors['field_errors'] = form.errors

        self.update_errors_with_params_not_on_form(errors, form)

        self._query_param_errors = errors
        if not errors:
            self.query_params = form.cleaned_data

    def update_errors_with_params_not_on_form(self, errors: dict, form: FormT) -> None:
        if not self.ignore_params_not_on_form:
            fields_not_on_form = self.request.GET.keys() - form.fields.keys()
            if fields_not_on_form:
                errors['undefined_fields'] = {
                    'message': "These provided fields are not defined in the API.",
                    'fields': list(fields_not_on_form),
                }

    def get_query_param_form(self, form_class: type[FormT] = None) -> FormT | None:
        form_class = form_class or self.get_query_param_form_class()
        # This makes the form validation logic optional, by skipping it in the methods above
        if not form_class:
            return None
        return form_class(**self.get_query_param_form_kwargs())

    def get_query_param_form_class(self) -> type[FormT]:
        return self.query_param_form_class

    def get_query_param_form_default_data(self) -> dict:
        # Pass the initial values of the non-required fields as default form data
        return {
            field_name: field.initial
            for field_name, field in self.get_query_param_form_class().base_fields.items()
            if not field.required
        }

    def get_query_param_form_kwargs(self) -> dict:
        return {
            'data': {
                # The form is always considered submitted (as it's validated in `get()`),
                # so always provide the default data
                **self.get_query_param_form_default_data(),
                **self.request.GET.dict(),
            },
        }

    def query_param_form_valid(self, *get_args, **get_kwargs):
        return super().get(self.request, *get_args, **get_kwargs)

    def query_param_form_invalid(self, form=None, *, errors: dict = None, status=HTTPStatus.BAD_REQUEST):
        serialized_error_dict = self.serialize_error_dict(errors or self._query_param_errors)
        return UTF8JsonResponse(serialized_error_dict, status=status)

    @classmethod
    def serialize_error_dict(cls, errors: dict) -> dict[str, Any]:
        return cls._serialize_error_item(errors)

    @classmethod
    def _serialize_error_item(cls, item: Any) -> dict | list | str:
        match item:
            case dict():
                if isinstance(item, ErrorDict) or hasattr(item, 'as_data'):
                    dict_items = item.as_data().items()
                else:
                    dict_items = item.items()
                return {key: cls._serialize_error_item(value) for key, value in dict_items}

            case list():
                if isinstance(item, ErrorList) or hasattr(item, 'as_data'):
                    list_items = item.as_data()
                else:
                    list_items = item
                return [cls._serialize_error_item(e) for e in list_items]

            case ValidationError():
                if hasattr(item, 'error_dict'):
                    return cls._serialize_error_item(item.error_dict)

                # If it doesn't have an `error_dict`, it will have an `error_list`
                # (see https://github.com/django/django/blob/4.2.2/django/core/exceptions.py#L143)
                error_list = item.error_list
                if len(error_list) > 1:
                    return cls._serialize_error_item(error_list)

                error_messages = item.messages
                assert len(error_messages) == 1
                # Include both `code` and `params` (if it exists), as they can be useful for API consumers
                error_dict = {
                    'message': error_messages[0],
                    'code': item.code,
                }
                if item.params:
                    error_dict['params'] = item.params
                return error_dict

            case _:
                return str(item)


class UTF8JsonResponse(JsonResponse):

    @override
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **{
            'json_dumps_params': {'ensure_ascii': False},  # Prevents replacing unicode characters with \u encoding
            **kwargs,
        })


class BazaarDataMixin(ABC, ViewTypeHint):
    bazaar_data: dict

    @override
    def setup(self, request, *args, **kwargs):
        from SkyCalc.models import JSONAPIResponseCache  # Avoids circular importing

        response_cache = JSONAPIResponseCache.HYPIXEL_BAZAAR_API
        try:
            response_cache.update_response_if_expired()
        except Exception as e:
            messages.error(request, mark_safe(f"""
                <h4 class="title">Could not update the Bazaar cache</h4>
                <p>Error message:</p>
                <pre style="margin-left: 2em;">{escape(e)}</pre>
            """))

        self.bazaar_data = response_cache.response or {}

        super().setup(request, *args, **kwargs)
