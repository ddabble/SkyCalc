from dataclasses import dataclass
from datetime import timedelta
from functools import cached_property
from typing import Final, override

from django.views.generic import TemplateView

from SkyCalc.api_response_utils import BazaarPriceChoice
from item.models import ForgeRecipe, ForgeRecipeItem, Item
from util.view_utils import BazaarDataMixin


@dataclass(kw_only=True)
class InputItemContextStruct:
    recipe_item: ForgeRecipeItem
    bazaar_price: float

    @cached_property
    def item(self) -> Item:
        return self.recipe_item.item

    @cached_property
    def num(self) -> int:
        return self.recipe_item.num_items

    @cached_property
    def total_price(self) -> float:
        return self.num * self.bazaar_price


@dataclass(kw_only=True)
class ForgeableItemContextStruct:
    recipe: ForgeRecipe
    bazaar_price: float
    input_items: list[InputItemContextStruct]

    @cached_property
    def output_item(self) -> Item:
        return self.recipe.output_item

    @cached_property
    def duration_seconds(self) -> int:
        return self.recipe.duration_seconds

    @cached_property
    def verbose_duration(self) -> str:
        return self.recipe.verbose_duration

    @cached_property
    def total_input_items_price(self) -> float:
        return sum(struct.total_price for struct in self.input_items)

    @cached_property
    def num_in_24h(self) -> float:
        return timedelta(hours=24) / self.recipe.duration

    @cached_property
    def single_slot_profit(self) -> float:
        return self.bazaar_price - self.total_input_items_price

    @cached_property
    def single_slot_profit_per_24h(self) -> float:
        return self.num_in_24h * self.single_slot_profit

    @cached_property
    def all_slots_profit(self) -> float:
        return ForgingView.NUM_FORGE_SLOTS * self.single_slot_profit

    @cached_property
    def all_slots_profit_per_24h(self) -> float:
        return self.num_in_24h * self.all_slots_profit


# TODO: Factor in the "Quick Forge" HOTM perk
class ForgingView(BazaarDataMixin, TemplateView):
    """
    Displays a table inspired by `HyMinions' "Forge" calculator <https://hyminions.herokuapp.com/forge>`_.
    """
    NUM_ROWS_ON_TINY_LAYOUT: Final = 5

    # TODO: Add a HOTM level cookie, to know how many forge slots are available
    NUM_FORGE_SLOTS: Final = 7

    template_name = 'calc/forging/forging.html'
    extra_context = {
        'page_title': "Forging Calculator",
    }

    @override
    def get_context_data(self, **kwargs):
        return {
            **self.static__get_context_data(bazaar_data=self.bazaar_data, **kwargs),
            **super().get_context_data(**kwargs),
        }

    @classmethod
    def static__get_context_data(cls, *, bazaar_data: dict, tiny_layout=False, **kwargs):
        recipes = (
            ForgeRecipe.objects.select_related('output_item__tier').prefetch_related('input_items_through__item__tier')
        )
        forgeable_item_structs: list[ForgeableItemContextStruct] = []
        for recipe in recipes:
            output_item_price = BazaarPriceChoice.BUY.get_price(recipe.output_item, bazaar_data)
            if output_item_price is None:
                continue

            recipe_item__price__tuples = [
                (recipe_item, BazaarPriceChoice.BUY.get_price(recipe_item.item, bazaar_data))
                for recipe_item in recipe.input_items_through.all()
            ]
            if any(price is None for _, price in recipe_item__price__tuples):
                continue

            forgeable_item_struct = ForgeableItemContextStruct(
                recipe=recipe,
                bazaar_price=output_item_price,
                input_items=[
                    InputItemContextStruct(
                        recipe_item=recipe_item,
                        bazaar_price=price,
                    )
                    for recipe_item, price in recipe_item__price__tuples
                ],
            )
            forgeable_item_structs.append(forgeable_item_struct)

        forgeable_item_structs.sort(key=lambda struct: struct.all_slots_profit_per_24h, reverse=True)

        if tiny_layout:
            forgeable_item_structs = forgeable_item_structs[:cls.NUM_ROWS_ON_TINY_LAYOUT]

        return {
            'forgeable_item_structs': forgeable_item_structs,
            'num_forge_slots': cls.NUM_FORGE_SLOTS,
            'tiny_layout': tiny_layout,
            **kwargs,
        }
