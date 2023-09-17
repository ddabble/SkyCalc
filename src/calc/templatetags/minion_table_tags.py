from collections.abc import Iterable

from django import template
from django.utils.safestring import SafeString, mark_safe

from item.templatetags.item_tags import coin_text
from minion.models import AutomatedShippingComponent
from ..views.minion import BoughtFromEnum, BoughtItemContextStruct, SoldItemContextStruct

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


@register.inclusion_tag('calc/minion/minion_table__bought_from_list.html')
def bought_from_list(item_structs: Iterable[BoughtItemContextStruct]) -> dict:
    item_dicts = [_bought_from_list__item_dict(item_struct) for item_struct in item_structs]
    return {
        'item_dicts': item_dicts,
    }


def _bought_from_list__item_dict(item_struct: BoughtItemContextStruct) -> dict:
    messages = []
    if item_struct.bought_from:
        bought_from_message = mark_safe(f"<i>{item_struct.bought_from.message}</i>")
        if item_struct.num > 0:
            if item_struct.bought_from.was_bought:
                messages.append(mark_safe(
                    f"Bought from {item_struct.bought_from} for {coin_text(item_struct.price)} each"
                ))
                if item_struct.bought_from == BoughtFromEnum.BAZAAR__NO_RECIPES:
                    messages.append(bought_from_message)
            else:
                if item_struct.bought_from == BoughtFromEnum.NONE__NOT_ON_BAZAAR:
                    messages.append(mark_safe(
                        f"<i>{item_struct.bought_from.message}, but found recipe:</i>"
                    ))
                else:
                    messages.append(bought_from_message)
        else:
            messages.append(bought_from_message)

    return {
        'item': item_struct.item,
        'num': item_struct.num,
        'messages': messages,
        'constituent_item_dicts': [_bought_from_list__item_dict(struct)
                                   for struct in item_struct.recipe_item_structs or []],
    }


@register.simple_tag
def takes_up_storage_slots_text(item_struct: SoldItemContextStruct) -> SafeString:
    storage_slots_str = "storage slot" if item_struct.num_storage_slots == 1 else "storage slots"
    return mark_safe(f"Takes up <b>{item_struct.num_storage_slots}</b> {storage_slots_str}")
