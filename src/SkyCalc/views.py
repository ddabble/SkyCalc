from collections.abc import Callable

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.shortcuts import redirect
from django.template.loader import render_to_string
from django.utils.safestring import mark_safe
from django.views import View
from django.views.generic import TemplateView

from calc.views.composter import ComposterOrganicMatterView
from item.views import UpdateItemsFromHypixelAPIView, UpdateItemsFromWikiView
from util.datetime_utils import long_datetime_format
from .models import JSONAPIResponseCache


class IndexView(TemplateView):
    template_name = 'SkyCalc/index.html'
    extra_context = {
        'page_title': "Home",
    }

    def get_context_data(self, **kwargs):
        return {
            'user_can_update_items_from_hypixel': UpdateItemsFromHypixelAPIView.user_has_permission(self.request.user),
            'user_can_update_items_from_wiki': UpdateItemsFromWikiView.user_has_permission(self.request.user),
            'rendered_composter_calculator': render_to_string(
                'calc/composter/composter_organic_matter__contents.html',
                context=ComposterOrganicMatterView.static__get_context_data(tiny_layout=True),
            ),
            **super().get_context_data(**kwargs),
        }


class UpdateBazaarCacheView(PermissionRequiredMixin, View):
    permission_required = ('SkyCalc.change_jsonapiresponsecache',)

    def post(self, request, *args, **kwargs):
        response_cache = JSONAPIResponseCache.HYPIXEL_BAZAAR_API
        if response_cache.update_response_if_expired():
            self.add_message(messages.success, request, "Bazaar cache successfully updated!")
        else:
            title_text = (
                f"Bazaar cache did not need updating, as it was updated less than"
                f" {response_cache.expiration_duration_display} ago"
                f" (at {long_datetime_format(response_cache.last_updated)})."
            )
            self.add_message(messages.info, request, title_text)

        return self.get_success_response()

    @staticmethod
    def add_message(message_method: Callable, request, title_text: str) -> None:
        message_method(request, mark_safe(f"""
            <h4 class="title">{title_text}</h4>
        """))

    @staticmethod
    def get_success_response():
        return redirect('index')
