from abc import abstractmethod
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING
from urllib.request import urlopen

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone as timezone_utils
from django.utils.functional import classproperty

from util.datetime_utils import verbosify_duration

if TYPE_CHECKING:
    # This import can only be used for type checking
    from . import forms


class APIResponseCache(models.Model):
    name = models.CharField(max_length=100, unique=True, verbose_name="name")
    url = models.URLField(max_length=500, unique=True, verbose_name="URL")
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
    @abstractmethod
    def response_form_class(self) -> type['forms.APIResponseCacheResponseForm']:
        """Returns a form class for changing only the ``response`` field."""
        ...

    def get_updated_response(self) -> str:
        with urlopen(self.url) as response:
            return response.read().decode()

    def update_response_if_expired(self) -> bool:
        if self.is_expired:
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

    class Meta:
        verbose_name = "JSON API response cache"
        verbose_name_plural = "JSON API response caches"

    @property
    def response_form_class(self) -> type['forms.JSONAPIResponseCacheResponseForm']:
        from .forms import JSONAPIResponseCacheResponseForm  # Avoids circular importing

        return JSONAPIResponseCacheResponseForm

    # noinspection PyPep8Naming,PyMethodParameters
    @classproperty
    def HYPIXEL_BAZAAR_API(cls):
        return cls.objects.get(name__iexact='Hypixel bazaar API')

    HYPIXEL_BAZAAR_API: 'JSONAPIResponseCache'

    # noinspection PyPep8Naming,PyMethodParameters
    @classproperty
    def HYPIXEL_ITEMS_API(cls):
        return cls.objects.get(name__iexact='Hypixel items API')

    HYPIXEL_ITEMS_API: 'JSONAPIResponseCache'


class HTMLAPIResponseCache(APIResponseCache):
    response = models.TextField(verbose_name="response")

    class Meta:
        verbose_name = "HTML API response cache"
        verbose_name_plural = "HTML API response caches"

    @property
    def response_form_class(self) -> type['forms.HTMLAPIResponseCacheResponseForm']:
        from .forms import HTMLAPIResponseCacheResponseForm  # Avoids circular importing

        return HTMLAPIResponseCacheResponseForm

    # noinspection PyPep8Naming,PyMethodParameters
    @classproperty
    def WIKI_MINION_DATA(cls):
        return cls.objects.get(name__iexact='SkyBlock (unofficial) wiki minion data')

    WIKI_MINION_DATA: 'HTMLAPIResponseCache'
