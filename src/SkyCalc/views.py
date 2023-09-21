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
from util.misc_utils import zigzag_index_of_grid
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
            **self.get_logo_context_data(),
            **super().get_context_data(**kwargs),
        }

    @staticmethod
    def get_logo_context_data() -> dict:
        # The `Minecraft.woff2` font renders characters that look like they're 8 pixels tall
        num_pixel_rows = 8
        # The rendered text "SkyCalc" looks like it's 37 pixels wide
        num_pixel_cols = 37
        pixel_size_in_pixels = 10
        fps = 10
        frame_duration = 1 / fps
        num_pixels_changed_per_frame = 10
        base_delay = 0.1  # Should be greater than 0 so that no pixels have already begun animating on page load
        return {
            'logo_num_pixel_cols': num_pixel_cols,
            'logo_num_pixel_rows': num_pixel_rows,
            'logo_pixel_size_in_pixels': pixel_size_in_pixels,
            'logo_clip_path_x': 0,
            'logo_clip_path_y': f"{(num_pixel_rows - 1) * pixel_size_in_pixels}px",
            'logo_fps': fps,
            'logo_pixel_animation_delays': [
                base_delay +
                frame_duration * (zigzag_index_of_grid(x, y, num_cols=num_pixel_cols, num_rows=num_pixel_rows)
                                  // num_pixels_changed_per_frame)
                for y in range(num_pixel_rows)
                for x in reversed(range(num_pixel_cols))  # Start at the top right instead of top left
            ],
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
