from collections.abc import Callable
from dataclasses import dataclass
from typing import Final

from django.views.generic import TemplateView

from SkyCalc.api_response_utils import BazaarPriceChoice
from SkyCalc.models import JSONAPIResponseCache
from item.models import ComposterDataComponent, Item


@dataclass(kw_only=True)
class ComposterContextStruct:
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
        composter_data_components = ComposterDataComponent.objects.select_related('item_ptr__tier')
        bazaar_data: dict = JSONAPIResponseCache.HYPIXEL_BAZAAR_API.response
        compost_buy_price: float = BazaarPriceChoice.BUY.get_price(Item.COMPOST, bazaar_data)

        def get_compost_price():
            return compost_buy_price

        composter_structs = [ComposterContextStruct(
            item=composter_data.item_ptr,
            num_per_compost=ComposterDataComponent.ORGANIC_MATTER_PER_COMPOST / composter_data.organic_matter_quantity,
            price=BazaarPriceChoice.BUY.get_price(composter_data.item_ptr, bazaar_data),
            get_compost_price=get_compost_price,
        ) for composter_data in composter_data_components]

        def composter_struct_key(struct: ComposterContextStruct):
            cost = struct.cost_per_compost
            if cost is None:
                # Sort items not on the Bazaar last
                return float('inf')
            return cost

        composter_structs.sort(key=composter_struct_key)

        if tiny_layout:
            composter_structs = composter_structs[:cls.NUM_ROWS_ON_TINY_LAYOUT]

        return {
            'composter_structs': composter_structs,
            'compost': Item.COMPOST,
            'compost_buy_price': compost_buy_price,
            'tiny_layout': tiny_layout,
            **kwargs,
        }
