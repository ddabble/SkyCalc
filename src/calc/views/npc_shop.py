import math
from dataclasses import dataclass
from functools import cached_property
from typing import Final, override

from django.views.generic import TemplateView

from SkyCalc.api_response_utils import BazaarPriceChoice
from item.models import Item
from util.view_utils import BazaarDataMixin


@dataclass(kw_only=True)
class NPCSellableContextStruct:
    item: Item
    bazaar_price: float

    @cached_property
    def profit(self) -> float:
        return self.item.npc_sell_price - self.bazaar_price

    @cached_property
    def num_to_sell_daily_limit(self) -> int:
        return math.floor(BazaarToNPCView.NPC_DAILY_SELL_LIMIT / self.item.npc_sell_price)

    @cached_property
    def total_profit(self) -> float:
        return self.num_to_sell_daily_limit * self.profit


class BazaarToNPCView(BazaarDataMixin, TemplateView):
    """
    Displays a table partly inspired by `Skyblock Finance's "Bazaar to NPC" table <https://skyblock.finance/items>`_.
    """
    NUM_ROWS_ON_TINY_LAYOUT: Final = 6
    # See the entry for "Apr 6, 2021" at https://hypixel-skyblock.fandom.com/wiki/Shops#History
    NPC_DAILY_SELL_LIMIT: Final = 200_000_000
    MAX_NUM_TO_SELL_DAILY_LIMIT: Final = 20_000

    template_name = 'calc/npc_shop/bazaar_to_npc.html'
    extra_context = {
        'page_title': "Bazaar to NPC Shop Calculator",
    }

    @override
    def get_context_data(self, **kwargs):
        return {
            **self.static__get_context_data(bazaar_data=self.bazaar_data, **kwargs),
            **super().get_context_data(**kwargs),
        }

    @classmethod
    def static__get_context_data(cls, *, bazaar_data: dict, tiny_layout=False, **kwargs):
        items = Item.objects.filter(npc_sell_price__gt=0).select_related('tier')
        npc_sellable_structs = []
        for item in items:
            buy_price = BazaarPriceChoice.BUY.get_price(item, bazaar_data)
            if buy_price is None or buy_price == 0:
                continue

            npc_sellable_struct = NPCSellableContextStruct(
                item=item,
                bazaar_price=buy_price,
            )
            if npc_sellable_struct.num_to_sell_daily_limit > cls.MAX_NUM_TO_SELL_DAILY_LIMIT:
                continue

            npc_sellable_structs.append(npc_sellable_struct)

        npc_sellable_structs.sort(key=lambda struct: struct.total_profit, reverse=True)

        if tiny_layout:
            npc_sellable_structs = npc_sellable_structs[:cls.NUM_ROWS_ON_TINY_LAYOUT]

        return {
            'npc_sellable_structs': npc_sellable_structs,
            'tiny_layout': tiny_layout,
            **kwargs,
        }
