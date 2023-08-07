import json
from urllib.request import urlopen

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.db.models import Model
from django.shortcuts import redirect
from django.utils.safestring import mark_safe
from django.views import View

from SkyCalc.deserializers import deserialize_and_update_items
from user.models import User
from util.admin_utils import link_to_admin_change_form
from .models import Item
from .templatetags.item_tags import item_text, tier_colored_text


class UpdateItemsFromAPIView(PermissionRequiredMixin, View):
    permission_required = (
        'item.add_item', 'item.change_item',
        'item.add_itemtier', 'item.change_itemtier',
        'item.add_itemcategory', 'item.change_itemcategory',
        'item.add_material', 'item.change_material',
    )

    def has_permission(self):
        return self.user_has_permission(self.request.user)

    def post(self, request, *args, **kwargs):
        # with urlopen(settings.ITEMS_API_URL) as file_response:
        #     json_response = file_response.read().decode()
        # decoded_json_response = json.loads(json_response)
        # created, updated = deserialize_and_update_items(decoded_json_response)
        #
        # self.add_objects_message(created, "created", request)
        # self.add_objects_message(updated, "updated", request)
        from SkyCalc import asdf
        asdf.parse_minion_data()

        return redirect('index')

    @classmethod
    def add_objects_message(cls, objects: list[Model], verb: str, request):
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
            <h5 class="title">{title_text}</h5>
            {contents_html or ""}
        """))

    @staticmethod
    def get_object_links(objects: list[Model]):
        links = []
        for obj in objects:
            if isinstance(obj, Item):
                link = item_text(obj, admin_link=True)
            elif item := (getattr(obj, 'item', None) or getattr(obj, 'item_ptr', None)):
                link = link_to_admin_change_form(obj, text=tier_colored_text(obj, item.tier))
            else:
                link = link_to_admin_change_form(obj)
            links.append(link)
        return links

    @classmethod
    def user_has_permission(cls, user: User):
        return user.has_perms(cls.permission_required)
