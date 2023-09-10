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
        sold_to_text_ = item_struct.sold_to.message
    return mark_safe(f"({sold_to_text_})")


@register.simple_tag
def sold_to_text(item_struct: SoldItemContextStruct) -> SafeString:
    if item_struct.sold_to.was_sold:
        sold_to_str = mark_safe(f"sold to {item_struct.sold_to}")
    else:
        sold_to_str = None
    return _base_sold_to_text(item_struct, sold_to_str)


@register.simple_tag
def overflowing_items_sold_to_text(item_struct: SoldItemContextStruct,
                                   automated_shipping: AutomatedShippingComponent) -> SafeString:
    if item_struct.sold_to.was_sold:
        shipping_str = f"<small>({automated_shipping.npc_sell_price_percentage_display} of NPC price)</small>"
        sold_to_str = mark_safe(f"sold using {item_struct.sold_to} {shipping_str},")
    else:
        sold_to_str = None
    return _base_sold_to_text(item_struct, sold_to_str)


@register.simple_tag
def bought_from_text(item_struct: BoughtItemContextStruct) -> SafeString:
    if item_struct.num > 0:
        if item_struct.bought_from.was_bought:
            bought_from_str = f"bought from {item_struct.bought_from} for {coin_text(item_struct.price)} each"
        else:
            bought_from_str = item_struct.bought_from.message
    else:
        bought_from_str = item_struct.bought_from.message
    return mark_safe(f"({bought_from_str})")


@register.simple_tag
def taking_up_storage_slots_text(item_struct: SoldItemContextStruct) -> SafeString:
    storage_slots_str = "storage slot" if item_struct.num_storage_slots == 1 else "storage slots"
    return mark_safe(f"""
        <small>
            - taking up {item_struct.num_storage_slots} {storage_slots_str}
        </small>
    """)
