import dataclasses
from abc import ABC
from collections import defaultdict
from collections.abc import Iterable
from copy import deepcopy
from dataclasses import dataclass
from enum import Enum, StrEnum
from itertools import chain
from math import ceil
from queue import SimpleQueue
from typing import Final, Self, override

from django.db.models import Prefetch, QuerySet
from django.utils.text import capfirst
from django.views.generic import TemplateView
from django.views.generic.edit import FormMixin

from SkyCalc.api_response_utils import BazaarPriceChoice
from SkyCalc.deserializers.caching import MinionItemConversionInputCache, RecipeCache, RecipeItemCache
from item.models import Item, Recipe, RecipeItem
from minion.models import (
    AutomatedShippingComponent, Minion, MinionConsumableComponent, MinionFuelComponent, MinionItem,
    MinionItemConversion, MinionItemConversionInput, MinionItemType, MinionSpeedBoosterComponent,
    MinionStorageComponent, MinionType,
)
from util.view_utils import BazaarDataMixin, QueryParameterFormMixin
from ..forms import MinionTableForm, MinionTableQueryForm, TableOrderByStruct

CompactingChoice = Recipe.CompactingChoice
FuelCostChoice = MinionTableForm.FuelCostChoice


class SoldToEnum(StrEnum):
    NPC = "an NPC"
    BAZAAR = "the Bazaar"
    AUTOMATED_SHIPPING = "automated shipping"
    NONE__NOT_ON_BAZAAR = "not sold on the Bazaar"
    NONE__LACK_OF_STORAGE = "destroyed due to lack of minion storage space"

    @property
    def was_sold(self) -> bool:
        return self in {self.NPC, self.BAZAAR, self.AUTOMATED_SHIPPING}

    @property
    def message(self) -> str:
        match self:
            case self.NPC | self.BAZAAR:
                return f"Sold to {self}"
            case self.AUTOMATED_SHIPPING:
                return f"Sold using {self}"
            case _:
                return capfirst(self)


class BoughtFromEnum(Enum):
    BAZAAR = "the Bazaar"
    NONE__NOT_ON_BAZAAR = "not sold on the Bazaar"
    NONE__NO_RECIPES = "found no recipes for this item"
    NONE__INFINITE_FUEL = "fuel duration is infinite"
    BAZAAR__NO_RECIPES = (BAZAAR, NONE__NO_RECIPES)

    @property
    def was_bought(self) -> bool:
        return self in {self.BAZAAR, self.BAZAAR__NO_RECIPES}

    @property
    def message(self) -> str:
        match self:
            case self.BAZAAR:
                return f"Bought from {self}"
            case self.BAZAAR__NO_RECIPES:
                _value, message = self.value
                return capfirst(message)
            case _:
                return capfirst(self)

    def __str__(self):
        if isinstance(self.value, tuple):
            value, _ = self.value
            return value
        return self.value


@dataclass
class NumMinionsBasedStruct(ABC):
    _num_minions: int = dataclasses.field(default=1, init=False, repr=False)

    @property
    def num_minions(self) -> int:
        return self._num_minions

    @num_minions.setter
    def num_minions(self, value: int) -> None:
        self._num_minions = value


@dataclass(kw_only=True)
class SoldItemContextStruct(NumMinionsBasedStruct):
    item: Item
    num: int | float  # This field is only used by `@dataclass`, and is replaced by a property below
    _num: int | float = dataclasses.field(init=False, repr=False)
    sold_to: SoldToEnum
    price: int | float
    overflow_priority: tuple[int, float] = None

    @property
    def num(self) -> int:
        return self.num_minions * self._num

    @num.setter
    def num(self, value: int) -> None:
        self._num = value

    @property
    def profit(self) -> int | float:
        return self.num * self.price

    @property
    def num_storage_slots(self) -> int:
        num_per_minion = self.num / self.num_minions
        # Assuming that all produced minion items stack up to 64 inside the minion
        # (items like eggs or ender pearls should stack up to 16 (like normally) once harvested)
        storage_slots_per_minion = ceil(num_per_minion / 64)
        return self.num_minions * storage_slots_per_minion


@dataclass(kw_only=True)
class BoughtItemContextStruct(NumMinionsBasedStruct):
    item: Item
    num: int | float  # This field is only used by `@dataclass`, and is replaced by a property below
    _num: int | float = dataclasses.field(init=False, repr=False)
    bought_from: BoughtFromEnum | None
    price: int | float
    shared_by_all_minions: bool = False
    recipe_item_structs: list[Self] = None

    @property
    def num(self) -> int:
        if self.shared_by_all_minions:
            return self._num
        else:
            return self.num_minions * self._num

    @num.setter
    def num(self, value: int) -> None:
        self._num = value

    @property
    def cost(self) -> int | float:
        if self.recipe_item_structs:
            return sum(struct.cost for struct in self.recipe_item_structs)
        else:
            return self.num * self.price

    @NumMinionsBasedStruct.num_minions.setter
    @override
    def num_minions(self, value: int) -> None:
        # This is logically equivalent to `super().num_minions = value`
        NumMinionsBasedStruct.num_minions.fset(self, value)

        for struct in self.recipe_item_structs or []:
            struct.num_minions = value


@dataclass(kw_only=True)
class ItemConversionContextStruct(NumMinionsBasedStruct):
    from_item: Item
    from_num: int | float  # This field is only used by `@dataclass`, and is replaced by a property below
    _from_num: int | float = dataclasses.field(init=False, repr=False)
    to_item: Item
    to_num: int | float  # This field is only used by `@dataclass`, and is replaced by a property below
    _to_num: int | float = dataclasses.field(init=False, repr=False)

    @property
    def from_num(self) -> int | float:
        return self.num_minions * self._from_num

    @from_num.setter
    def from_num(self, value: int) -> None:
        self._from_num = value

    @property
    def to_num(self) -> int | float:
        return self.num_minions * self._to_num

    @to_num.setter
    def to_num(self, value: int) -> None:
        self._to_num = value


@dataclass(kw_only=True)
class MinionContextStruct(NumMinionsBasedStruct):
    """Most fields are ``None`` by default to allow progressively providing them."""
    minion: Minion

    produced_item_structs: list[SoldItemContextStruct] = None

    item_conversion_structs: list[ItemConversionContextStruct] = None
    post_conversion_item_structs: list[SoldItemContextStruct] = None

    total_storage_slots: int
    overflowing_item_structs: list[SoldItemContextStruct] = None
    harvested_item_structs: list[SoldItemContextStruct] = None

    deleted_item_structs: list[SoldItemContextStruct] = None

    fuel_item_structs: list[BoughtItemContextStruct]

    @property
    def produced_items_profit(self) -> int | float:
        return sum(struct.profit for struct in self.produced_item_structs)

    @property
    def post_conversion_items_profit(self) -> int | float:
        return sum(struct.profit for struct in self.post_conversion_item_structs)

    @property
    def shipped_profit(self) -> int | float:
        return sum(struct.profit for struct in self.overflowing_item_structs)

    @property
    def fuel_cost(self) -> int | float:
        """Returns a negative number."""
        total_cost = -sum(struct.cost for struct in self.fuel_item_structs)
        assert total_cost <= 0
        return total_cost

    @property
    def harvested_profit(self) -> int | float:
        harvested_profit = sum(struct.profit for struct in self.harvested_item_structs)
        harvested_profit += self.fuel_cost
        harvested_profit += self.shipped_profit
        return harvested_profit

    @NumMinionsBasedStruct.num_minions.setter
    @override
    def num_minions(self, value: int) -> None:
        current_value = self.num_minions
        # This is logically equivalent to `super().num_minions = value`
        NumMinionsBasedStruct.num_minions.fset(self, value)

        # Calculate the original `total_storage_slots` before multiplying by `value`
        self.total_storage_slots = value * self.total_storage_slots // current_value

        struct: NumMinionsBasedStruct
        for struct in chain(
                self.produced_item_structs, self.item_conversion_structs, self.post_conversion_item_structs,
                self.overflowing_item_structs, self.harvested_item_structs, self.deleted_item_structs,
                self.fuel_item_structs,
        ):
            struct.num_minions = value


@dataclass(kw_only=True)
class MinionTypeContextStruct:
    type: MinionType
    boost_multiplier: int | float
    minion_items_used: list[MinionItem]
    minion_structs: list[MinionContextStruct]

    def set_num_minions(self, num: int) -> None:
        for struct in self.minion_structs:
            struct.num_minions = num


class MinionTableView(BazaarDataMixin, QueryParameterFormMixin, FormMixin, TemplateView):
    """
    Displays a calculator in the shape of a form and a sortable result table,
    heavily inspired by https://hypixel-skyblock.fandom.com/wiki/Calculator:MinionFullProfitTable.
    """
    form_class = MinionTableForm
    query_param_form_class = MinionTableQueryForm
    ignore_params_not_on_form = True
    template_name = 'calc/minion/minion_table.html'
    extra_context = {
        'page_title': "Minion Calculator",
    }

    LISTED_MINION_TIERS: Final = {
        struct.tier_value
        for struct in query_param_form_class.TIER_ORDER_BY_STRUCTS
    }

    @override
    def get_initial(self):
        initial = {}
        for field_name, field in self.form_class.base_fields.items():
            initial[field_name] = field.initial
        return initial

    @override
    def get_form_kwargs(self):
        return {
            **super().get_form_kwargs(),
            'data': {
                **self.get_initial(),
                **self.request.GET.dict(),
            },
            'request_user': self.request.user,
        }

    @override
    def get_form(self, form_class=None):
        form = super().get_form(form_class=form_class)
        # Validate the form so that its `cleaned_data` always can be used
        # (default values are added through `get_form_kwargs()` for when no query params are present)
        form.is_valid()
        return form

    @override
    def get_context_data(self, **kwargs):
        context_data = super().get_context_data(**kwargs)
        valid_form: MinionTableForm = context_data['form']
        if not valid_form.is_valid():
            # Use a form with default values to populate the table
            valid_form = self.form_class(data=self.get_initial(), request_user=self.request.user)
            assert valid_form.is_valid()

        order_by_struct: TableOrderByStruct = self.query_params['order_by']

        # Get cleaned form data
        duration_seconds: int = 60 * 60 * valid_form.cleaned_data['duration_hours']
        num_minions: int = valid_form.cleaned_data['num_minions']
        fuel_cost_choice: FuelCostChoice | None = valid_form.cleaned_data['fuel_cost']
        shipping: MinionItem | None = valid_form.cleaned_data['automated_shipping']
        other_minion_items: QuerySet[MinionItem] | None = valid_form.cleaned_data['other_minion_items']
        player_is_present: bool = valid_form.cleaned_data['player_is_present']
        personal_deletor_items: QuerySet[Item] | None = valid_form.cleaned_data['personal_deletor_items']
        bazaar_price_choice: BazaarPriceChoice = valid_form.cleaned_data['bazaar_price']

        # Get some related minion item fields
        # noinspection PyUnresolvedReferences
        shipping_component: AutomatedShippingComponent | None = shipping.automated_shipping if shipping else None
        storage_component: MinionStorageComponent | None = None
        if other_minion_items:
            try:
                # The form will ensure that there's at most one minion storage item
                storage_component = other_minion_items.get(storage__isnull=False).storage
            except MinionItem.DoesNotExist:
                pass

        # Collect all the different minion items from the form, and prefetch related fields used in the code below
        all_minion_items = valid_form.get_all_minion_items(
            new_base_queryset=MinionItem.objects.select_related(
                'item_ptr__tier',
                *MinionItem.RELATED_FIELDS,
            ).prefetch_related(
                Prefetch('types', queryset=MinionItemType.objects.prefetch_related(
                    'only_used_by',
                    Prefetch('item_conversions',
                             queryset=MinionItemConversion.objects.filter(input_items=None)
                             .select_related('output_item__tier'),
                             to_attr='item_conversions_with_no_input_items'),
                )),
            ),
        )
        if not player_is_present:
            # Remove items requiring the player to be present
            all_minion_items = [minion_item for minion_item in all_minion_items
                                if not minion_item.requires_presence]

        recipe_cache = RecipeCache(
            queryset=Recipe.objects.prefetch_related('input_items_through__item__tier'),
        )
        recipe_item_cache = RecipeItemCache(
            queryset=RecipeItem.objects.select_related('item__tier', 'recipe__output_item__tier'),
        )
        minion_item_conversion_input_cache = MinionItemConversionInputCache(
            queryset=MinionItemConversionInput.objects.select_related('item__tier',
                                                                      'item_conversion__output_item__tier'),
        )

        minion_type_structs = self.get_minion_type_structs(
            duration_seconds=duration_seconds,
            fuel_cost_choice=fuel_cost_choice,
            storage_component=storage_component,
            shipping_component=shipping_component,
            all_minion_items=all_minion_items,
            num_minions=num_minions,
            personal_deletor_items=personal_deletor_items,
            bazaar_price_choice=bazaar_price_choice,
            order_by_struct=order_by_struct,
            recipe_cache=recipe_cache,
            recipe_item_cache=recipe_item_cache,
            minion_item_conversion_input_cache=minion_item_conversion_input_cache,
        )

        return {
            'table_header_dicts': self.get_table_header_dicts(order_by_struct),
            'minion_type_structs': minion_type_structs,
            'num_minions': num_minions,
            'automated_shipping_component': shipping_component,

            'current_query_params': self.request.GET,
            'query_params_not_on_form': {name: value for name, value in self.request.GET.items()
                                         if name not in self.form_class.base_fields},
            **context_data,
        }

    def get_minion_type_structs(
            self, *,
            duration_seconds: int,
            fuel_cost_choice: FuelCostChoice | None,
            storage_component: MinionStorageComponent | None,
            shipping_component: AutomatedShippingComponent | None,
            all_minion_items: Iterable[MinionItem],
            num_minions: int,
            personal_deletor_items: Iterable[Item] | None,
            bazaar_price_choice: BazaarPriceChoice,
            order_by_struct: TableOrderByStruct,
            recipe_cache: RecipeCache,
            recipe_item_cache: RecipeItemCache,
            minion_item_conversion_input_cache: MinionItemConversionInputCache,
    ) -> list[MinionTypeContextStruct]:
        # Group each minion type with its displayed minions
        minions = Minion.objects.default_order_by().select_related('type', 'item_ptr__tier')
        minion_types = (
            MinionType.objects.default_order_by()
            .prefetch_minions(minion_queryset=minions)
            .prefetch_related('production_items_through__item__tier')
        )
        minion_type: MinionType
        minion: Minion
        minion_type__and__minions__tuples = [
            (
                minion_type,
                [minion for minion in minion_type.minions.all()
                 if minion.tier in self.LISTED_MINION_TIERS],
            )
            for minion_type in minion_types
        ]

        # Prepare some values that are used by / apply to all minions
        compacting_options = self.get_compacting_options(all_minion_items)
        extra_storage_slots = storage_component.slots if storage_component else 0
        personal_deletor_items_set = set(personal_deletor_items) if personal_deletor_items else set()

        minion_type_structs = []
        for minion_type, minions in minion_type__and__minions__tuples:
            minion_items_for_minion_type = [
                minion_item for minion_item in all_minion_items
                if not minion_item.only_used_by or minion_type in minion_item.only_used_by
            ]
            minion_item_types = set(
                item_type
                for minion_item in minion_items_for_minion_type
                for item_type in minion_item.types.all()
            )

            fuel_item_structs = self.get_fuel_item_structs(
                fuel_cost_choice, minion_items_for_minion_type, duration_seconds, recipe_cache,
            )

            produced_item_and_num_tuples = self.get_produced_item_and_num_tuples(minion_type, minion_item_types)
            produced_item__to__converted_item = self.get__produced_item__to__converted_item(
                minion_item_types, produced_item_and_num_tuples, minion_item_conversion_input_cache)

            boost_multiplier = self.get_boost_multiplier(minion_type, minion_items_for_minion_type, num_minions)
            boosted_duration_seconds = boost_multiplier * duration_seconds

            minion_structs = self.get_minion_structs(
                minions=minions,
                boosted_duration_seconds=boosted_duration_seconds,
                produced_item_and_num_tuples=produced_item_and_num_tuples,
                produced_item__to__converted_item=produced_item__to__converted_item,
                shipping_component=shipping_component,
                bazaar_price_choice=bazaar_price_choice,
                recipe_item_cache=recipe_item_cache,
                fuel_item_structs=fuel_item_structs,
                compacting_options=compacting_options,
                extra_storage_slots=extra_storage_slots,
                personal_deletor_items=personal_deletor_items_set,
            )

            minion_type_structs.append(MinionTypeContextStruct(
                type=minion_type,
                boost_multiplier=boost_multiplier,
                minion_items_used=minion_items_for_minion_type,
                minion_structs=minion_structs,
            ))

        self.multiply_numbers_by_num_minions(minion_type_structs, num_minions)
        self.sort_minion_type_structs(minion_type_structs, order_by_struct)
        return minion_type_structs

    def get_fuel_item_structs(
            self, fuel_cost_choice: FuelCostChoice | None,
            minion_items: Iterable[MinionItem], duration_seconds: int,
            recipe_cache: RecipeCache,
    ) -> list[BoughtItemContextStruct]:
        fuel_item_structs = []
        if fuel_cost_choice == FuelCostChoice.DONT_USE:
            return fuel_item_structs

        for minion_item in minion_items:
            fuel_or_consumable: MinionFuelComponent | MinionConsumableComponent | None = (
                    getattr(minion_item, 'minion_fuel', None)
                    or getattr(minion_item, 'consumable', None)
            )
            if fuel_or_consumable:
                fuel_item_structs.append(self.get_fuel_item_struct(
                    fuel_cost_choice, fuel_or_consumable, duration_seconds, recipe_cache))

        return fuel_item_structs

    def get_fuel_item_struct(
            self, fuel_cost_choice: FuelCostChoice | None,
            fuel_or_consumable: MinionFuelComponent | MinionConsumableComponent, duration_seconds: int,
            recipe_cache: RecipeCache,
    ) -> BoughtItemContextStruct:
        minion_item: MinionItem = fuel_or_consumable.item_ptr
        item = minion_item.item_ptr
        num_fuels_used = duration_seconds / fuel_or_consumable.duration_seconds

        if isinstance(fuel_or_consumable, MinionFuelComponent) and fuel_or_consumable.is_duration_infinite:
            fuel_item_struct = BoughtItemContextStruct(
                item=item,
                num=0,
                bought_from=BoughtFromEnum.NONE__INFINITE_FUEL,
                price=0,
            )
        else:
            fuel_item_struct = self.get_bought_item_struct(
                item, num_fuels_used, recipe_cache,
                buy_recipe_items=fuel_cost_choice == FuelCostChoice.RECIPE_BAZAAR,
            )

        if minion_item.shared_by_all_minions:
            fuel_item_struct.shared_by_all_minions = True
        return fuel_item_struct

    def get_bought_item_struct(
            self, item: Item, num: int | float, recipe_cache: RecipeCache, *, buy_recipe_items=False,
    ) -> BoughtItemContextStruct:
        if buy_recipe_items:
            return self.get_bought_item_struct__through_recipe(item, num, recipe_cache)
        else:
            item_struct = self.get_bought_item_struct__simple(item, num)
            if item_struct.bought_from == BoughtFromEnum.NONE__NOT_ON_BAZAAR:
                # If no recipes are found, the returned struct should equal `item_struct`
                return dataclasses.replace(
                    self.get_bought_item_struct__through_recipe(item, num, recipe_cache),
                    bought_from=item_struct.bought_from,
                )
            else:
                return item_struct

    def get_bought_item_struct__simple(self, item: Item, num: int | float) -> BoughtItemContextStruct:
        price, bought_from = BazaarPriceChoice.BUY.get_price__and__bought_from(item, self.bazaar_data)
        return BoughtItemContextStruct(
            item=item,
            num=num,
            bought_from=bought_from,
            price=price,
        )

    def get_bought_item_struct__through_recipe(self, item: Item, num: int | float,
                                               recipe_cache: RecipeCache) -> BoughtItemContextStruct:
        recipes: list[Recipe] = recipe_cache.get(output_item=item)
        if not recipes:
            # Try without buying the recipe items, and replace `bought_from` to indicate that no recipes were found
            item_struct = self.get_bought_item_struct__simple(item, num)
            return dataclasses.replace(
                item_struct,
                bought_from=(BoughtFromEnum.BAZAAR__NO_RECIPES if item_struct.bought_from.was_bought
                             else BoughtFromEnum.NONE__NO_RECIPES),
            )
        else:
            # Choose the recipe with the fewest output items (preferably just 1)
            recipe = sorted(recipes, key=lambda recipe_: recipe_.num_output_items)[0]
            recipe_item_structs = []
            # In most cases: `num_output_items == 1`, and so this will simply equal `num`
            num_recipes_needed = num / recipe.num_output_items
            input_item_through: RecipeItem
            for input_item_through in recipe.input_items_through.all():
                num_input_items = num_recipes_needed * input_item_through.num_items
                recipe_item_structs.append(self.get_bought_item_struct__simple(
                    input_item_through.item, num_input_items,
                ))

            return BoughtItemContextStruct(
                item=item,
                num=num,
                bought_from=None,
                price=0,
                recipe_item_structs=recipe_item_structs,
            )

    @staticmethod
    def get_compacting_options(all_minion_items: Iterable[MinionItem]) -> list[CompactingChoice]:
        compacting_options = []
        for minion_item in all_minion_items:
            item_types = set(minion_item.types.all())
            if MinionItemType.COMPACTOR in item_types:
                compacting_options.append(CompactingChoice.NORMAL)
            if MinionItemType.SUPER_COMPACTOR in item_types:
                compacting_options.append(CompactingChoice.SUPER)

        return compacting_options

    @staticmethod
    def get_produced_item_and_num_tuples(
            minion_type: MinionType, minion_item_types: Iterable[MinionItemType]) -> list[tuple[Item, int | float]]:
        # noinspection PyUnresolvedReferences
        item_conversions_with_no_input_items: list[MinionItemConversion] = [
            item_conversion
            for item_type in minion_item_types
            # `item_conversions_with_no_input_items` is an attribute set through a `Prefetch` call in the code above
            for item_conversion in item_type.item_conversions_with_no_input_items
        ]

        return [
            *[
                (production_item.item, production_item.num_items)
                for production_item in minion_type.production_items_through.all()
            ],
            *[
                (item_conversion.output_item, item_conversion.num_output_items)
                for item_conversion in item_conversions_with_no_input_items
            ],
        ]

    @staticmethod
    def get__produced_item__to__converted_item(
            minion_item_types: Iterable[MinionItemType],
            produced_item_and_num_tuples: Iterable[tuple[Item, int | float]],
            minion_item_conversion_input_cache: MinionItemConversionInputCache,
    ) -> dict[Item, Item]:
        produced_item__to__converted_item = {}
        for item_type in minion_item_types:
            for item, _num in produced_item_and_num_tuples:
                item_conversion_inputs = minion_item_conversion_input_cache.get(item=item,
                                                                                for_minion_item_type=item_type)
                if item_conversion_inputs:
                    # Assuming that each item has (at most) one minion item conversion
                    assert len(item_conversion_inputs) == 1
                    (item_conversion_input,) = item_conversion_inputs

                    item_conversion = item_conversion_input.item_conversion
                    output_item = item_conversion.output_item
                    # Assuming that all minion item conversions (with input items) have one input and output item
                    # (i.e. a 100% conversion)
                    assert item_conversion_input.num_items == item_conversion.num_output_items == 1
                    produced_item__to__converted_item[item] = output_item

        return produced_item__to__converted_item

    @staticmethod
    def get_boost_multiplier(minion_type: MinionType, minion_items_for_minion_type: Iterable[MinionItem],
                             num_minions: int) -> int | float:
        boost_multiplier = 1
        for minion_item in minion_items_for_minion_type:
            speed_booster: MinionSpeedBoosterComponent | None
            if speed_booster := getattr(minion_item, 'speed_booster', None):
                boost_multiplier += speed_booster.boost_percentage_multiplier

        # The inferno minion has a special ability that boosts the speed of all inferno minions by 18%
        # for each minion (including if there's only one minion in total) up to a maximum of 180%
        if minion_type.short_name == "Inferno":
            boost_multiplier += min(num_minions * 0.18, 1.8)

        return boost_multiplier

    def get_minion_structs(
            self, *,
            minions: Iterable[Minion],
            boosted_duration_seconds: int | float,
            produced_item_and_num_tuples: Iterable[tuple[Item, int | float]],
            produced_item__to__converted_item: dict[Item, Item],
            shipping_component: AutomatedShippingComponent | None,
            bazaar_price_choice: BazaarPriceChoice,
            recipe_item_cache: RecipeItemCache,
            fuel_item_structs: list[BoughtItemContextStruct],
            compacting_options: Iterable[CompactingChoice],
            extra_storage_slots: int,
            personal_deletor_items: set[Item],
    ) -> list[MinionContextStruct]:
        minion_structs = []
        for minion in minions:
            num_harvests = boosted_duration_seconds * minion.harvests_per_second
            total_storage_slots = minion.storage_slots + extra_storage_slots

            minion_struct = MinionContextStruct(
                minion=minion,
                total_storage_slots=total_storage_slots,
                # Deep copy the structs, so that not all the minions use the same instances
                fuel_item_structs=deepcopy(fuel_item_structs),
            )
            self.fill_with_produced_and_converted_items(
                minion_struct,
                num_harvests=num_harvests,
                produced_item_and_num_tuples=produced_item_and_num_tuples,
                produced_item__to__converted_item=produced_item__to__converted_item,
                bazaar_price_choice=bazaar_price_choice,
                recipe_item_cache=recipe_item_cache,
                compacting_options=compacting_options,
            )
            self.sort_items__and__fill_with_harvested_and_overflowing_items(
                minion_struct,
                shipping_component=shipping_component,
            )
            self.delete_personal_deletor_items(minion_struct, personal_deletor_items=personal_deletor_items)

            minion_structs.append(minion_struct)

        return minion_structs

    def fill_with_produced_and_converted_items(
            self, minion_struct: MinionContextStruct, *,
            num_harvests: int | float,
            produced_item_and_num_tuples: Iterable[tuple[Item, int | float]],
            produced_item__to__converted_item: dict[Item, Item],
            bazaar_price_choice: BazaarPriceChoice,
            recipe_item_cache: RecipeItemCache,
            compacting_options: Iterable[CompactingChoice],
    ) -> None:
        produced_item_structs = []

        pre_compacting_item_to_num = defaultdict(float)
        # "post-conversion" as in after conversions have been made
        post_conversion_item_structs: list[SoldItemContextStruct] = []
        item_conversion_structs = []
        for item, base_num in produced_item_and_num_tuples:
            num = base_num * num_harvests
            price, sold_to, _overflow_priority = self.get__price__sold_to__and__overflow_priority(
                item, bazaar_price_choice,
            )
            produced_item_structs.append(SoldItemContextStruct(
                item=item,
                num=num,
                sold_to=sold_to,
                price=price,
            ))

            converted_item = produced_item__to__converted_item.get(item)
            if converted_item:
                item_conversion_structs.append(ItemConversionContextStruct(
                    from_item=item,
                    from_num=num,
                    to_item=converted_item,
                    # For these item conversions, it's a 100% conversion
                    # (see the comment on minion item conversions in `get__produced_item__to__converted_item()`)
                    to_num=num,
                ))
                item = converted_item

            pre_compacting_item_to_num[item] += num

        self.compact_items(
            item_to_num=pre_compacting_item_to_num,
            bazaar_price_choice=bazaar_price_choice,
            recipe_item_cache=recipe_item_cache,
            compacting_options=compacting_options,
            item_conversion_structs__out=item_conversion_structs,
            post_conversion_item_structs__out=post_conversion_item_structs,
        )

        minion_struct.produced_item_structs = produced_item_structs
        minion_struct.item_conversion_structs = item_conversion_structs
        minion_struct.post_conversion_item_structs = post_conversion_item_structs

    def compact_items(
            self, *,
            item_to_num: dict[Item, int | float],
            bazaar_price_choice: BazaarPriceChoice,
            recipe_item_cache: RecipeItemCache,
            compacting_options: Iterable[CompactingChoice],
            item_conversion_structs__out: list[ItemConversionContextStruct],
            post_conversion_item_structs__out: list[SoldItemContextStruct],
    ) -> None:
        post_compacting_item_to_num = self.get_compacted_items(
            item_to_num, compacting_options, recipe_item_cache,
            item_conversion_structs__out=item_conversion_structs__out,
        )
        for item, num in post_compacting_item_to_num.items():
            price, sold_to, overflow_priority = self.get__price__sold_to__and__overflow_priority(
                item, bazaar_price_choice,
            )
            post_conversion_item_structs__out.append(SoldItemContextStruct(
                item=item,
                num=num,
                sold_to=sold_to,
                price=price,
                overflow_priority=overflow_priority,
            ))

    @classmethod
    def sort_items__and__fill_with_harvested_and_overflowing_items(
            cls, minion_struct: MinionContextStruct, *, shipping_component: AutomatedShippingComponent | None,
    ) -> None:
        harvested_item_structs = []
        overflowing_item_structs = []
        storage_slots_used = 0

        # Sort the items so that the ones with the highest priority to remain inside the minion's storage
        # are placed first, or - in other words - so that the ones overflowing (shipped/destroyed) first
        # are placed last
        minion_struct.post_conversion_item_structs.sort(key=lambda struct: struct.overflow_priority, reverse=True)
        for item_struct in minion_struct.post_conversion_item_structs:
            remaining_slots = minion_struct.total_storage_slots - storage_slots_used
            item: Item = item_struct.item
            if shipping_component and item.npc_sell_price is not None:
                shipped_price = shipping_component.npc_sell_price_multiplier * item.npc_sell_price
                sold_to = SoldToEnum.AUTOMATED_SHIPPING
            else:
                shipped_price = 0
                sold_to = SoldToEnum.NONE__LACK_OF_STORAGE
            overflowing_item_struct = dataclasses.replace(
                item_struct,
                price=shipped_price,
                sold_to=sold_to,
            )

            if remaining_slots <= 0:
                overflowing_item_structs.append(overflowing_item_struct)
                continue

            slots_for_item = item_struct.num_storage_slots
            if slots_for_item <= remaining_slots:
                storage_slots_used += slots_for_item
                item_struct_copy = dataclasses.replace(item_struct)
                harvested_item_structs.append(item_struct_copy)
            else:
                storage_slots_used += remaining_slots
                num = item_struct.num
                # Assuming produced minion items stack up to 64 inside the minion
                # (see the comment in `SoldItemContextStruct.num_storage_slots()`)
                num_overflowed = max(num - remaining_slots * 64, 0)
                num_harvested = num - num_overflowed
                overflowing_item_structs.append(dataclasses.replace(
                    overflowing_item_struct,
                    num=num_overflowed,
                ))
                harvested_item_structs.append(dataclasses.replace(
                    item_struct,
                    num=num_harvested,
                ))

        minion_struct.overflowing_item_structs = overflowing_item_structs
        minion_struct.harvested_item_structs = harvested_item_structs

    @staticmethod
    def delete_personal_deletor_items(minion_struct: MinionContextStruct, *, personal_deletor_items: set[Item]) -> None:
        deleted_item_structs = []
        new_harvested_item_structs = []
        for item_struct in minion_struct.harvested_item_structs:
            if item_struct.item in personal_deletor_items:
                deleted_item_structs.append(item_struct)
            else:
                new_harvested_item_structs.append(item_struct)

        minion_struct.harvested_item_structs = new_harvested_item_structs
        minion_struct.deleted_item_structs = deleted_item_structs

    @staticmethod
    def multiply_numbers_by_num_minions(minion_type_structs: list[MinionTypeContextStruct], num_minions: int) -> None:
        if num_minions == 1:
            # No need to multiply all numbers by 1
            return

        for struct in minion_type_structs:
            struct.set_num_minions(num_minions)

    @staticmethod
    def sort_minion_type_structs(minion_type_structs: list[MinionTypeContextStruct],
                                 order_by_struct: TableOrderByStruct) -> None:
        def minion_type_struct_key(minion_type_struct: MinionTypeContextStruct):
            if order_by_struct.is_tier:
                minion_structs = minion_type_struct.minion_structs
                if order_by_struct.tier_index < len(minion_structs):
                    minion_struct = minion_structs[order_by_struct.tier_index]
                else:
                    minion_struct = minion_structs[-1]
                return minion_struct.harvested_profit
            else:
                return minion_type_struct.type.name

        minion_type_structs.sort(key=minion_type_struct_key, reverse=order_by_struct.reverse)

    @classmethod
    def get_compacted_items(
            cls, item_to_num: dict[Item, int | float], compacting_options: Iterable[CompactingChoice],
            cache: RecipeItemCache, *, item_conversion_structs__out: list[ItemConversionContextStruct]
    ) -> dict[Item, int | float]:
        item_to_num = defaultdict(float, item_to_num)
        compacting_options = sorted(
            # Filter out `CompactingChoice.NO`
            filter(lambda option: option != CompactingChoice.NO, compacting_options),
            # Sort the options in "increasing" order - i.e. super last (and normal first)
            key=lambda option: 1 if option == CompactingChoice.SUPER else 0,
        )

        queue = SimpleQueue()
        for item, num in item_to_num.items():
            queue.put((item, num))

        while not queue.empty():
            item, num = queue.get()
            for compacting_choice in compacting_options:
                input_items_through = cache.get(item=item, compacting=compacting_choice)
                if input_items_through:
                    # DEV: Find a better way to pick a compacting recipe, especially if more items get multiple
                    #      compacting recipes for the same `CompactingChoice`, like Wheat does
                    if item.pk == 'WHEAT' and compacting_choice == CompactingChoice.SUPER:
                        input_items_through = [
                            input_item_through for input_item_through in input_items_through
                            # Wheat has two `SUPER` compacting recipes: Enchanted Bread and Enchanted Wheat
                            if input_item_through.recipe.output_item.pk != 'ENCHANTED_BREAD'
                        ]

                    # Assuming that each item has (at most) one compacting recipe of each kind (CompactingChoice)
                    assert len(input_items_through) == 1
                    (input_item_through,) = input_items_through

                    compacting_recipe = input_item_through.recipe
                    output_item = compacting_recipe.output_item

                    num_item_conversions = num // input_item_through.num_items
                    remaining_input_items = num % input_item_through.num_items
                    # Item conversions can only happen if there's enough to make at least 1
                    if num_item_conversions >= 1:
                        num_compacted_items = num_item_conversions * compacting_recipe.num_output_items
                        item_to_num[output_item] += num_compacted_items
                        item_to_num[item] = remaining_input_items
                        item_conversion_structs__out.append(ItemConversionContextStruct(
                            from_item=item,
                            from_num=num - remaining_input_items,
                            to_item=output_item,
                            to_num=num_compacted_items,
                        ))
                        queue.put((output_item, item_to_num[output_item]))
                        break

        return {
            item: num
            for item, num in item_to_num.items()
            if num > 0
        }

    def get__price__sold_to__and__overflow_priority(
            self, item: Item, bazaar_price_choice: BazaarPriceChoice,
    ) -> tuple[int | float, SoldToEnum, tuple[int, float]]:
        item_bazaar_price = bazaar_price_choice.get_price(item, self.bazaar_data)
        # The `overflow_priority` logic below is purely based on educated guessing
        match item_bazaar_price, item.npc_sell_price:
            case None, None:
                price, sold_to = 0, SoldToEnum.NONE__NOT_ON_BAZAAR
                # Unsellable items overflow last
                overflow_priority = (3, 0)
            case None, float():
                price, sold_to = item.npc_sell_price, SoldToEnum.NPC
                # Items only sold to NPCs, and that have the lowest price, overflow first
                overflow_priority = (1, item.npc_sell_price)
            case float(), None:
                price, sold_to = item_bazaar_price, SoldToEnum.BAZAAR
                # Unsellable items (to an NPC) overflow last
                overflow_priority = (3, 0)
            case float(), float():
                if item_bazaar_price >= item.npc_sell_price:
                    price, sold_to = item_bazaar_price, SoldToEnum.BAZAAR
                else:
                    price, sold_to = item.npc_sell_price, SoldToEnum.NPC
                # Items sold to NPCs and the Bazaar overflow second to last;
                # among these, the ones having the lowest NPC price overflow first
                overflow_priority = (2, item.npc_sell_price)
            case _:
                raise ValueError(f"Unexpected value types: {item_bazaar_price=} {item.npc_sell_price=}")

        return price, sold_to, overflow_priority

    @classmethod
    def get_table_header_dicts(cls, order_by_struct: TableOrderByStruct) -> list[dict]:
        table_header_dicts = []
        for struct in cls.query_param_form_class.ORDER_BY_STRUCTS:
            current = struct.value == order_by_struct.value
            if current:
                struct = order_by_struct
                # Get the inverse URL query value (i.e. toggle the `-` prefix)
                clicked_order_by = struct.with_reverse(not struct.reverse).url_query_value
            else:
                struct = struct.with_reverse(False)
                clicked_order_by = struct.default_url_query_value
            table_header_dicts.append({
                'label': struct.label,
                'order_by': clicked_order_by,
                'current': current,
                'ascending': not struct.reverse,  # This is only used if `current == True`
            })

        return table_header_dicts
