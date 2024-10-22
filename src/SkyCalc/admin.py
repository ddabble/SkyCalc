from django.contrib import admin
from django.utils.safestring import SafeString, mark_safe
from django.utils.timesince import timesince

from util.datetime_utils import long_datetime_format
from util.templatetags.html_tags import urlize_target_blank
from .forms import APIResponseCacheForm, HTMLAPIResponseCacheForm, JSONAPIResponseCacheForm
from .models import APIResponseCache, HTMLAPIResponseCache, JSONAPIResponseCache


class APIResponseCacheAdmin(admin.ModelAdmin):
    list_display = [
        'name', 'get_url', 'get_comment', 'get_last_updated', 'get_expiration_duration_minutes', 'get_is_expired',
    ]
    list_filter = ['expiration_duration_minutes']
    search_fields = ['name', 'url', 'comment']
    ordering = ['name']

    form: APIResponseCacheForm

    @admin.display(ordering='url', description=APIResponseCache._meta.get_field('url').verbose_name)
    def get_url(self, response_cache: APIResponseCache) -> SafeString:
        return urlize_target_blank(response_cache.url)

    @admin.display(ordering='comment', description=APIResponseCache._meta.get_field('comment').verbose_name)
    def get_comment(self, response_cache: APIResponseCache) -> SafeString:
        return urlize_target_blank(response_cache.comment)

    @admin.display(ordering='last_updated', description=APIResponseCache._meta.get_field('last_updated').verbose_name)
    def get_last_updated(self, response_cache: APIResponseCache) -> SafeString:
        return mark_safe(f'{long_datetime_format(response_cache.last_updated)}<br/>'
                         f'<span style="opacity: 75%;">({timesince(response_cache.last_updated)} ago)</span>')

    @admin.display(ordering='expiration_duration_minutes', description="expiration duration")
    def get_expiration_duration_minutes(self, response_cache: APIResponseCache) -> str:
        return response_cache.expiration_duration_display

    @admin.display(boolean=True, description="is currently expired")
    def get_is_expired(self, response_cache: APIResponseCache) -> bool:
        return response_cache.is_expired


class JSONAPIResponseCacheAdmin(APIResponseCacheAdmin):
    form = JSONAPIResponseCacheForm


class HTMLAPIResponseCacheAdmin(APIResponseCacheAdmin):
    form = HTMLAPIResponseCacheForm


admin.site.register(JSONAPIResponseCache, JSONAPIResponseCacheAdmin)
admin.site.register(HTMLAPIResponseCache, HTMLAPIResponseCacheAdmin)
