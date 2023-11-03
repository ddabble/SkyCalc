from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Final

from django.views.generic import TemplateView

from SkyCalc.api_response_utils import BazaarPriceChoice
from SkyCalc.models import JSONAPIResponseCache
from item.models import CompostableComponent, Item


@dataclass(kw_only=True)
class CompostableContextStruct:
    item: Item
    num_per_compost: float
    price: float | None
    get_compost_price: Callable[[], float]

    @property
    def is_sold(self):
        return self.price is not None

    @property
    def cost_per_compost(self) -> float | None:
        if not self.is_sold:
            return None
        return self.num_per_compost * self.price

    @property
    def profit_per_compost(self) -> float | None:
        if not self.is_sold:
            return None
        return self.get_compost_price() - self.cost_per_compost


class ComposterOrganicMatterView(TemplateView):
    """
    Displays a table heavily inspired by the "Organic Matter Table" at
    https://hypixel-skyblock.fandom.com/wiki/Composter#Organic_Matter.
    """
    NUM_ROWS_ON_TINY_LAYOUT: Final = 3

    template_name = 'calc/composter/composter_organic_matter.html'
    extra_context = {
        'page_title': "Composter Calculator",
    }

    def get_context_data(self, **kwargs):
        return {
            **self.static__get_context_data(**kwargs),
            **super().get_context_data(**kwargs),
        }

    @classmethod
    def static__get_context_data(cls, *, tiny_layout=False, **kwargs):
        compostables = CompostableComponent.objects.select_related('item_ptr__tier')
        bazaar_data: dict = JSONAPIResponseCache.HYPIXEL_BAZAAR_API.response
        compost_buy_price: float = BazaarPriceChoice.BUY.get_price(Item.COMPOST, bazaar_data)

        compostable_structs = cls.get_compostable_structs(compostables, compost_buy_price, bazaar_data, tiny_layout)

        return {
            'compostable_structs': compostable_structs,
            'compost': Item.COMPOST,
            'compost_buy_price': compost_buy_price,
            'tiny_layout': tiny_layout,
            **kwargs,
        }

    @classmethod
    def get_compostable_structs(cls, compostables: Iterable[CompostableComponent], compost_buy_price: float,
                                bazaar_data: dict, tiny_layout: bool) -> list[CompostableContextStruct]:
        def get_compost_price():
            return compost_buy_price

        compostable_structs = [CompostableContextStruct(
            item=compostable.item_ptr,
            num_per_compost=CompostableComponent.ORGANIC_MATTER_PER_COMPOST / compostable.organic_matter_quantity,
            price=BazaarPriceChoice.BUY.get_price(compostable.item_ptr, bazaar_data),
            get_compost_price=get_compost_price,
        ) for compostable in compostables]

        def compostable_struct_key(struct: CompostableContextStruct):
            cost = struct.cost_per_compost
            if cost is None:
                # Sort items not on the Bazaar last
                return float('inf')
            return cost

        compostable_structs.sort(key=compostable_struct_key)

        if tiny_layout:
            compostable_structs = compostable_structs[:cls.NUM_ROWS_ON_TINY_LAYOUT]

        return compostable_structs
