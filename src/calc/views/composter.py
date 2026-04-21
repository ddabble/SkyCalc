from collections.abc import Iterable
from dataclasses import dataclass
from functools import cached_property
from typing import Final, override

from django.views.generic import TemplateView

from SkyCalc.api_response_utils import BazaarPriceChoice
from item.models import CompostableComponent, Item
from util.view_utils import BazaarDataMixin


@dataclass(frozen=True, kw_only=True)
class FuelContextStruct:
    item: Item
    fuel_amount: int
    price: float
    bought_from_shop: bool = False

    @cached_property
    def num_per_compost(self) -> float:
        return CompostableComponent.MACHINE_FUEL_PER_COMPOST / self.fuel_amount

    @cached_property
    def cost_per_compost(self) -> float:
        return self.num_per_compost * self.price


@dataclass(frozen=True, kw_only=True)
class ComposterCalculationDataStruct:
    compost_price: float
    best_fuel_struct: FuelContextStruct


@dataclass(frozen=True, kw_only=True)
class CompostableContextStruct:
    item: Item
    num_per_compost: float
    price: float | None
    calculation_data: ComposterCalculationDataStruct

    @cached_property
    def is_sold(self):
        return self.price is not None

    @cached_property
    def cost_per_compost(self) -> float | None:
        if not self.is_sold:
            return None
        return self.num_per_compost * self.price

    @cached_property
    def profit_per_compost(self) -> float | None:
        if not self.is_sold:
            return None
        return (
                self.calculation_data.compost_price
                - self.cost_per_compost
                - self.calculation_data.best_fuel_struct.cost_per_compost
        )


class ComposterOrganicMatterView(BazaarDataMixin, TemplateView):
    """
    Displays a table heavily inspired by the "Organic Matter Table" at
    https://hypixelskyblock.minecraft.wiki/w/Composter#Organic_Matter.
    """
    NUM_ROWS_ON_TINY_LAYOUT: Final = 3
    # DEV: Turn this into a model (similar to `CompostableComponent`) if more items are added to the game
    FUEL_ITEM__TO__FUEL_AMOUNT: Final = {
        Item.BIOFUEL: 3000,
        Item.OIL_BARREL: 10_000,
        Item.VOLTA: 10_000,
    }
    FUEL_ITEM__TO__SHOP_PRICE: Final = {
        Item.BIOFUEL: 20_000,  # See https://hypixelskyblock.minecraft.wiki/w/Biofuel#Obtaining
    }

    template_name = 'calc/composter/composter_organic_matter.html'
    extra_context = {
        'page_title': "Composter Calculator",
    }

    @override
    def get_context_data(self, **kwargs):
        return {
            **self.static__get_context_data(bazaar_data=self.bazaar_data, **kwargs),
            **super().get_context_data(**kwargs),
        }

    @classmethod
    def static__get_context_data(cls, *, bazaar_data: dict, tiny_layout=False, **kwargs):
        compostables = CompostableComponent.objects.select_related('item_ptr__tier')
        compost_buy_price: float = BazaarPriceChoice.BUY.get_price(Item.COMPOST, bazaar_data)

        fuel_structs = cls.get_fuel_structs(bazaar_data, tiny_layout)
        best_fuel_struct = fuel_structs[0]
        calculation_data = ComposterCalculationDataStruct(
            compost_price=compost_buy_price,
            best_fuel_struct=best_fuel_struct,
        )
        compostable_structs = cls.get_compostable_structs(compostables, calculation_data, bazaar_data, tiny_layout)

        return {
            'compostable_structs': compostable_structs,
            'compost': Item.COMPOST,
            'compost_buy_price': compost_buy_price,
            'fuel_structs': fuel_structs,
            'best_fuel_struct': best_fuel_struct,
            'tiny_layout': tiny_layout,
            **kwargs,
        }

    @classmethod
    def get_compostable_structs(
            cls, compostables: Iterable[CompostableComponent],
            calculation_data: ComposterCalculationDataStruct, bazaar_data: dict, tiny_layout: bool,
    ) -> list[CompostableContextStruct]:
        compostable_structs = [CompostableContextStruct(
            item=compostable.item_ptr,
            num_per_compost=CompostableComponent.ORGANIC_MATTER_PER_COMPOST / compostable.organic_matter_quantity,
            price=BazaarPriceChoice.BUY.get_price(compostable.item_ptr, bazaar_data),
            calculation_data=calculation_data,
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

    @classmethod
    def get_fuel_structs(cls, bazaar_data: dict, tiny_layout: bool) -> list[FuelContextStruct]:
        fuel_structs = []
        for item, fuel_amount in cls.FUEL_ITEM__TO__FUEL_AMOUNT.items():
            price = BazaarPriceChoice.BUY.get_price(item, bazaar_data)
            shop_price = cls.FUEL_ITEM__TO__SHOP_PRICE.get(item)
            bought_from_shop = (
                    shop_price is not None
                    and (price is None or shop_price < price)
            )

            fuel_structs.append(FuelContextStruct(
                item=item,
                fuel_amount=fuel_amount,
                price=shop_price if bought_from_shop else price,
                bought_from_shop=bought_from_shop,
            ))

        fuel_structs.sort(key=lambda struct: struct.cost_per_compost)

        if tiny_layout:
            fuel_structs = fuel_structs[:cls.NUM_ROWS_ON_TINY_LAYOUT]

        return fuel_structs
