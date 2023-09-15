from typing import Any

from django import template
from django.template.defaultfilters import floatformat
from django.utils.safestring import SafeString, mark_safe

from util.color_utils import MinecraftColor
from util.misc_utils import format_num_str
from util.templatetags.html_tags import anchor_tag, colored_text
from ..models import Item, ItemTier

register = template.Library()


@register.simple_tag
def tier_colored_text(text: Any, tier: ItemTier, *, classes="tier-colored-text") -> SafeString:
    return colored_text(text, tier.color_code_display, classes=classes)


@register.simple_tag
def num_text(num: int | float) -> SafeString:
    return colored_text(format_num_str(num), MinecraftColor.GREEN)


@register.simple_tag
def item_text(item: Item, *, text_suffix="", link=False, link_classes="item-link") -> SafeString:
    item_html = tier_colored_text(item, item.tier)
    if text_suffix:
        item_html = mark_safe(f"{item_html}{text_suffix}")
    if link:
        return anchor_tag(item.get_absolute_url(), item_html, classes=link_classes)
    return item_html


@register.simple_tag
def num_items_text(num: int | float, item: Item, *, link=False, link_classes="item-link") -> SafeString:
    item_html = item_text(item, link=link, link_classes=link_classes)
    return mark_safe(f"""<span class="no-wrap">
        {num_text(num)} {item_html}
    </span>""")


@register.simple_tag
def coin_text(coins: int | float, *, classes="no-wrap coins-text") -> SafeString:
    num_str = floatformat(coins, "-1g" if abs(coins) < 100 else "0g")
    coins_str = "coin" if coins == 1 else "coins"
    return mark_safe(f'<span class="{classes}">{num_str} {coins_str}</span>')
