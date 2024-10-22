from abc import ABC, abstractmethod
from typing import override

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.db.models import Model
from django.http import HttpResponseRedirect
from django.urls import NoReverseMatch, reverse
from django.utils.safestring import SafeString, mark_safe
from django.views import View
from django.views.generic import DetailView

from SkyCalc.api_response_utils import BazaarPriceChoice
from SkyCalc.deserializers import hypixel, wiki
from SkyCalc.deserializers.caching import LazyCacheStruct
from SkyCalc.models import HTMLAPIResponseCache, JSONAPIResponseCache
from user.models import User
from util.templatetags.html_tags import anchor_tag
from util.view_utils import BazaarDataMixin
from .models import Item
from .templatetags.item_tags import item_text, tier_colored_text


class ItemDetailView(BazaarDataMixin, DetailView):
    model = Item
    queryset = Item.objects.select_related_objects()
    template_name = 'item/item_detail.html'
    context_object_name = 'item'

    @override
    def get_context_data(self, **kwargs):
        item: Item = self.object
        return {
            'bazaar_buy_price': BazaarPriceChoice.BUY.get_price(item, self.bazaar_data),
            **super().get_context_data(**kwargs),
        }


class UpdateItemsFromAPIBaseView(PermissionRequiredMixin, View, ABC):

    def has_permission(self):
        return self.user_has_permission(self.request.user)

    @abstractmethod
    def post(self, request, *args, **kwargs):
        ...

    @classmethod
    def add_objects_message(cls, objects: list[Model], verb: str, request) -> None:
        if objects:
            title_text = f"The following objects were {verb}:"
            object_links = cls.get_object_links(objects)
            new_line = "\n"
            contents_html = f"""
                <ul class="object-link-list">
                    {new_line.join(f"<li>{obj_link}</li>" for obj_link in object_links)}
                </ul>
            """
        else:
            title_text = f"No objects were {verb}."
            contents_html = None

        messages.info(request, mark_safe(f"""
            <h4 class="title">{title_text}</h4>
            {contents_html or ""}
        """))

    @classmethod
    def get_object_links(cls, objects: list[Model]) -> list[SafeString]:
        links = []
        for obj in objects:
            try:
                link = cls.get_object_link(obj)
            except NoReverseMatch:
                error_message = f'<small>(no link found)</small>'
                link = mark_safe(f"{obj} {error_message}")
            except Exception as e:
                error_message = f'<span style="color: red;">{e}</span>'
                link = mark_safe(f"{obj} ({error_message})")
            links.append(link)
        return links

    @staticmethod
    def get_object_link(obj: Model) -> SafeString:
        if isinstance(obj, Item):
            text = item_text(obj)
        elif item := (getattr(obj, 'item', None) or getattr(obj, 'item_ptr', None)):
            # Try to get an item-colored text, if possible
            # noinspection PyBroadException
            try:
                text = tier_colored_text(obj, item.tier)
            except Exception:
                text = str(obj)
        else:
            text = str(obj)

        if hasattr(obj, 'get_absolute_url'):
            link = anchor_tag(obj.get_absolute_url(), text)
        else:
            link = f"{text} <i><small>(no link found)</small></i>"
        return mark_safe(link)

    def get_success_response(self):
        # Redirect to the current page
        return HttpResponseRedirect(self.request.META.get('HTTP_REFERER', reverse('index')))

    @classmethod
    def user_has_permission(cls, user: User) -> bool:
        return user.has_perms(cls.permission_required)


class UpdateItemsFromHypixelAPIView(UpdateItemsFromAPIBaseView):
    permission_required = (
        'SkyCalc.change_jsonapiresponsecache',
        'item.add_item', 'item.change_item',
        'item.add_itemtier', 'item.change_itemtier',
        'item.add_itemcategory', 'item.change_itemcategory',
        'item.add_material', 'item.change_material',
    )

    def post(self, request, *args, **kwargs):
        model_caches = LazyCacheStruct()
        response_cache = JSONAPIResponseCache.HYPIXEL_ITEMS_API
        response_cache.update_response_if_expired(force_update=True)

        changed_items_struct = hypixel.deserialize_and_update_items(response_cache.response, model_caches=model_caches)

        self.add_objects_message(changed_items_struct.created, "created", request)
        self.add_objects_message(changed_items_struct.updated, "updated", request)

        return self.get_success_response()


class UpdateItemsFromWikiView(UpdateItemsFromAPIBaseView):
    permission_required = (
        'SkyCalc.change_htmlapiresponsecache',
        'item.change_minion',
        'item.add_minionproductionitem', 'item.change_minionproductionitem',
        'item.add_minionitemconversion', 'item.change_minionitemconversion',
        'item.add_recipe', 'item.change_recipe',
    )

    def post(self, request, *args, **kwargs):
        model_caches = LazyCacheStruct()
        response_cache = HTMLAPIResponseCache.WIKI_MINION_DATA
        response_cache.update_response_if_expired(force_update=True)

        changed_objs_struct = wiki.deserialize_and_update_objects(
            minion_data_lua_response=response_cache.response,
            model_caches=model_caches,
        )

        self.add_objects_message(changed_objs_struct.created, "created", request)
        self.add_objects_message(changed_objs_struct.updated, "updated", request)
        self.add_objects_message(changed_objs_struct.deleted, "deleted", request)

        return self.get_success_response()
