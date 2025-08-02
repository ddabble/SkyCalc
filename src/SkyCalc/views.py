from collections.abc import Callable
from typing import override

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.http import HttpResponseRedirect
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.safestring import mark_safe
from django.views import View
from django.views.generic import TemplateView

from calc.views.composter import ComposterOrganicMatterView
from calc.views.forging import ForgingView
from calc.views.npc_shop import BazaarToNPCView
from util.misc_utils import zigzag_index_of_grid
from util.view_utils import BazaarDataMixin
from .models import JSONAPIResponseCache


class IndexView(BazaarDataMixin, TemplateView):
    template_name = 'SkyCalc/index.html'
    extra_context = {
        'page_title': "Home",
    }

    @override
    def get_context_data(self, **kwargs):
        rendered_composter_calculator = render_to_string(
            'calc/composter/composter_organic_matter__contents.html',
            context=ComposterOrganicMatterView.static__get_context_data(
                bazaar_data=self.bazaar_data, tiny_layout=True,
            ),
        )
        rendered_bazaar_to_npc_calculator = render_to_string(
            'calc/npc_shop/bazaar_to_npc__contents.html',
            context=BazaarToNPCView.static__get_context_data(
                bazaar_data=self.bazaar_data, tiny_layout=True,
            ),
        )
        rendered_forging_calculator = render_to_string(
            'calc/forging/forging__contents.html',
            context=ForgingView.static__get_context_data(
                bazaar_data=self.bazaar_data, tiny_layout=True,
            ),
        )
        return {
            'rendered_composter_calculator': rendered_composter_calculator,
            'rendered_bazaar_to_npc_calculator': rendered_bazaar_to_npc_calculator,
            'rendered_forging_calculator': rendered_forging_calculator,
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
        response_cache.update_response_if_expired(force_update=True)
        self.add_message(messages.success, request, "Bazaar cache successfully updated!")
        return self.get_success_response()

    @staticmethod
    def add_message(message_method: Callable, request, title_text: str) -> None:
        message_method(request, mark_safe(f"""
            <h4 class="title">{title_text}</h4>
        """))

    def get_success_response(self):
        # Redirect to the current page
        return HttpResponseRedirect(self.request.META.get('HTTP_REFERER', reverse('index')))
