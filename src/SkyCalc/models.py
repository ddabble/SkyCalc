from abc import abstractmethod
from datetime import datetime, timedelta, timezone
from typing import Final, Self, TYPE_CHECKING, override
from urllib.request import urlopen

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone as timezone_utils

from util.datetime_utils import verbosify_duration
from util.model_utils import ModelInstanceDescriptor

if TYPE_CHECKING:
    # This import can only be used for type checking
    from . import forms


class APIResponseCache(models.Model):
    name = models.CharField(max_length=100, unique=True, verbose_name="name")
    url = models.URLField(max_length=500, unique=True, verbose_name="URL")
    comment = models.TextField(blank=True, verbose_name="comment")
    last_updated = models.DateTimeField(default=timezone_utils.now, verbose_name="last updated")
    expiration_duration_minutes = models.PositiveIntegerField(
        default=30,
        verbose_name="expiration duration (minutes)",
        help_text="The duration in minutes (after the 'Last updated' field) before this response cache is considered"
                  " expired, which indicates that an updated response should be retrieved.",
    )
    response: dict | str

    class Meta:
        abstract = True

    @override
    def __str__(self):
        return self.name

    @property
    def expiration_duration(self) -> timedelta:
        return timedelta(minutes=self.expiration_duration_minutes)

    @property
    def expiration_duration_display(self) -> str:
        return verbosify_duration(self.expiration_duration)

    @property
    def expiration_time(self) -> datetime:
        return self.last_updated + self.expiration_duration

    @property
    def is_expired(self) -> bool:
        return timezone_utils.now() >= self.expiration_time

    @property
    def time_since_last_update(self) -> timedelta:
        return timezone_utils.now() - self.last_updated

    @property
    def time_since_last_update__display(self) -> str:
        return verbosify_duration(self.time_since_last_update)

    @property
    @abstractmethod
    def response_form_class(self) -> type['forms.APIResponseCacheResponseForm']:
        """Returns a form class for changing only the ``response`` field."""
        ...

    def get_updated_response(self) -> str:
        with urlopen(self.url) as response:
            return response.read().decode()

    def update_response_if_expired(self, *, force_update=False) -> bool:
        if self.is_expired or force_update:
            data = {'response': self.get_updated_response()}
            form = self.response_form_class(data, instance=self)
            if not form.is_valid():
                raise ValidationError(
                    "The %(form_class)s had errors: %(errors)s",
                    params={'form_class': self.response_form_class.__name__, 'errors': form.errors},
                )
            instance: APIResponseCache = form.save(commit=False)
            instance.last_updated = timezone_utils.now()
            instance.save()
            self.refresh_from_db()
            return True
        return False

    @staticmethod
    def datetime_from_timestamp(timestamp_millis: int) -> datetime:
        datetime_obj = datetime.utcfromtimestamp(timestamp_millis / 1000)
        return datetime_obj.replace(tzinfo=timezone.utc)


class JSONAPIResponseCache(APIResponseCache):
    response = models.JSONField(verbose_name="response")

    HYPIXEL_BAZAAR_API: Final[Self] = ModelInstanceDescriptor(name='Hypixel Bazaar API')
    HYPIXEL_ITEMS_API: Final[Self] = ModelInstanceDescriptor(name='Hypixel items API')

    class Meta:
        verbose_name = "JSON API response cache"
        verbose_name_plural = "JSON API response caches"

    @property
    @override
    def response_form_class(self) -> type['forms.JSONAPIResponseCacheResponseForm']:
        from .forms import JSONAPIResponseCacheResponseForm  # Avoids circular importing

        return JSONAPIResponseCacheResponseForm


class HTMLAPIResponseCache(APIResponseCache):
    response = models.TextField(verbose_name="response")

    WIKI_MINION_DATA: Final[Self] = ModelInstanceDescriptor(name='SkyBlock (unofficial) wiki minion data')

    class Meta:
        verbose_name = "HTML API response cache"
        verbose_name_plural = "HTML API response caches"

    @property
    @override
    def response_form_class(self) -> type['forms.HTMLAPIResponseCacheResponseForm']:
        from .forms import HTMLAPIResponseCacheResponseForm  # Avoids circular importing

        return HTMLAPIResponseCacheResponseForm
