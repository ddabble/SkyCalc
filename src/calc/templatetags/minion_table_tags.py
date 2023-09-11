from django import template
from django.utils.safestring import SafeString, mark_safe

from item.templatetags.item_tags import coin_text
from minion.models import AutomatedShippingComponent
from ..views import BoughtItemContextStruct, SoldItemContextStruct

register = template.Library()


def _base_sold_to_text(item_struct: SoldItemContextStruct, sold_to_str: SafeString | None) -> SafeString:
    if item_struct.sold_to.was_sold:
        sold_to_text_ = f"{sold_to_str} for {coin_text(item_struct.price)} each"
    else:
        sold_to_text_ = f"<i>{item_struct.sold_to.message}</i>"
    return mark_safe(sold_to_text_)


@register.simple_tag
def sold_to_text(item_struct: SoldItemContextStruct) -> SafeString:
    if item_struct.sold_to.was_sold:
        sold_to_str = mark_safe(f"Sold to {item_struct.sold_to}")
    else:
        sold_to_str = None
    return _base_sold_to_text(item_struct, sold_to_str)


@register.simple_tag
def overflowing_items_sold_to_text(item_struct: SoldItemContextStruct,
                                   automated_shipping: AutomatedShippingComponent) -> SafeString:
    if item_struct.sold_to.was_sold:
        shipping_str = f"<i>(<b>{automated_shipping.npc_sell_price_percentage_display}</b> of NPC price)</i>"
        sold_to_str = mark_safe(f"Sold using {item_struct.sold_to} {shipping_str},")
    else:
        sold_to_str = None
    return _base_sold_to_text(item_struct, sold_to_str)


@register.simple_tag
def bought_from_text(item_struct: BoughtItemContextStruct) -> SafeString:
    bought_from_message = f"<i>{item_struct.bought_from.message}</i>"
    if item_struct.num > 0:
        if item_struct.bought_from.was_bought:
            bought_from_str = f"Bought from {item_struct.bought_from} for {coin_text(item_struct.price)} each"
        else:
            bought_from_str = bought_from_message
    else:
        bought_from_str = bought_from_message
    return mark_safe(bought_from_str)


@register.simple_tag
def takes_up_storage_slots_text(item_struct: SoldItemContextStruct) -> SafeString:
    storage_slots_str = "storage slot" if item_struct.num_storage_slots == 1 else "storage slots"
    return mark_safe(f"Takes up <b>{item_struct.num_storage_slots}</b> {storage_slots_str}")
