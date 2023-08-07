from typing import Any

from django import template

from util.admin_utils import link_to_admin_change_form
from util.templatetags.html_tags import colored_text
from ..models import Item, ItemTier

register = template.Library()


@register.simple_tag
def tier_colored_text(text: Any, tier: ItemTier, *, classes="tier-colored-text"):
    return colored_text(text, tier.color_code_display, classes=classes)


@register.simple_tag
def item_text(item: Item, *, admin_link=False, classes="item-link"):
    text = tier_colored_text(item, item.tier)
    if admin_link:
        return link_to_admin_change_form(item, text=text, classes=classes)
    else:
        return text
