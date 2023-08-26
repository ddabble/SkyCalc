from collections import defaultdict
from collections.abc import Iterable
from copy import deepcopy
from math import ceil
from queue import SimpleQueue

from django.db.models import Prefetch, QuerySet
from django.views.generic import TemplateView
from django.views.generic.edit import FormMixin

from SkyCalc.api_response_utils import BazaarPriceChoice
from SkyCalc.deserializers.caching import MinionItemConversionInputCache, RecipeItemCache
from SkyCalc.models import JSONAPIResponseCache
from item.models import Item, Recipe, RecipeItem
from minion.models import (
    AutomatedShippingComponent, Minion, MinionFuelComponent, MinionItem, MinionItemConversion,
    MinionItemConversionInput, MinionItemType,
    MinionSpeedBoosterComponent,
    MinionStorageComponent, MinionType,
)
from util.view_utils import QueryParameterFormMixin
from .forms import MinionTableForm, MinionTableQueryForm, TableOrderByStruct

CompactingChoice = Recipe.CompactingChoice
FuelCostChoice = MinionTableForm.FuelCostChoice


class MinionTableView(QueryParameterFormMixin, FormMixin, TemplateView):
    form_class = MinionTableForm
    query_param_form_class = MinionTableQueryForm
    ignore_params_not_on_form = True
    template_name = 'calc/minion_table.html'

    def get_initial(self):
        initial = {}
        for field_name, field in MinionTableForm.base_fields.items():
            initial[field_name] = field.initial
        return initial

    def get_form_kwargs(self):
        return {
            **super().get_form_kwargs(),
            'data': {
                **self.get_initial(),
                **self.request.GET.dict(),
            },
        }

    def get_form(self, form_class=None):
        form = super().get_form(form_class=form_class)
        # Validate the form so that its `cleaned_data` always can be used
        # (default values are added through `get_form_kwargs()` for when no query params are present)
        form.is_valid()
        return form

    def get_context_data(self, **kwargs):
        context_data = super().get_context_data(**kwargs)
        valid_form: MinionTableForm = context_data['form']
        if not valid_form.is_valid():
            # Use a form with default values to populate the table
            valid_form = MinionTableForm(data=self.get_initial())
            assert valid_form.is_valid()

        # Get cleaned form data
        duration_seconds: int = 60 * 60 * valid_form.cleaned_data['duration_hours']
        num_minions: int = valid_form.cleaned_data['num_minions']
        fuel: MinionItem | None = valid_form.cleaned_data['fuel']
        fuel_cost_choice: FuelCostChoice | None = valid_form.cleaned_data['fuel_cost']
        shipping: MinionItem | None = valid_form.cleaned_data['automated_shipping']
        minion_upgrades: list[MinionItem] = [
            valid_form.cleaned_data[field_name]
            for field_name in ('upgrade_1', 'upgrade_2')
            if valid_form.cleaned_data[field_name]
        ]
        other_minion_items: QuerySet[MinionItem] | None = valid_form.cleaned_data['other_minion_items']
        personal_deletor_items: QuerySet[Item] | None = valid_form.cleaned_data['personal_deletor_items']
        bazaar_price_choice: BazaarPriceChoice = valid_form.cleaned_data['bazaar_price']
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

        listed_minion_tiers = {
            struct.tier_value
            for struct in MinionTableQueryForm.TIER_ORDER_BY_STRUCTS
        }

        minions = Minion.objects.default_order_by().select_related('type', 'item_ptr__tier')
        minion_types = (MinionType.objects.default_order_by()
                        .prefetch_minions(minion_queryset=minions)
                        .prefetch_related('production_items_through__item__tier'))
        minion_type: MinionType
        minion: Minion
        minion_type__and__minions__tuples = [
            (
                minion_type,
                [minion for minion in minion_type.minions.all()
                 if minion.tier in listed_minion_tiers],
            )
            for minion_type in minion_types
        ]

        bazaar_data: dict = JSONAPIResponseCache.HYPIXEL_BAZAAR_API.response
        recipe_item_cache = RecipeItemCache(
            queryset=RecipeItem.objects.select_related('item__tier', 'recipe__output_item__tier'),
        )
        minion_item_conversion_input_cache = MinionItemConversionInputCache(
            queryset=MinionItemConversionInput.objects.select_related('item__tier',
                                                                      'item_conversion__output_item__tier'),
        )

        fuel_item_dicts = []
        match fuel_cost_choice:
            case FuelCostChoice.BAZAAR:
                item = fuel.item_ptr
                # noinspection PyUnresolvedReferences
                fuel_component: MinionFuelComponent = fuel.minion_fuel
                num_fuels_used = duration_seconds / fuel_component.duration_seconds

                if fuel_component.is_duration_infinite:
                    num_fuels_used = 0
                    bought_from = "fuel duration is infinite"
                    price = 0
                else:
                    price = BazaarPriceChoice.BUY.get_price(item, bazaar_data)
                    if price is None:
                        bought_from = "not on the Bazaar"
                        price = 0
                    else:
                        bought_from = "bought from the Bazaar"

                fuel_item_dicts.append({
                    'item': item,
                    'num': num_fuels_used,
                    'bought_from': bought_from,
                    'price': price,
                })
                fuel_cost = num_fuels_used * price

            case FuelCostChoice.RECIPE_BAZAAR:
                item = fuel.item_ptr
                # noinspection PyUnresolvedReferences
                fuel_component: MinionFuelComponent = fuel.minion_fuel
                num_fuels_used = duration_seconds / fuel_component.duration_seconds
                fuel_cost = 0

                if fuel_component.is_duration_infinite:
                    fuel_item_dicts.append({
                        'item': item,
                        'num': 0,
                        'bought_from': "fuel duration is infinite",
                        'price': 0,
                    })
                else:
                    recipe = (
                        Recipe.objects.prefetch_related('input_items_through__item__tier')
                        .filter(output_item=item)
                        # Choose the recipe with the fewest output items (preferably just 1)
                        .order_by('num_output_items').first()
                    )
                    if not recipe:
                        fuel_item_dicts.append({
                            'item': item,
                            'num': num_fuels_used,
                            'bought_from': "found no recipes for this item",
                            'price': 0,
                        })
                    else:
                        recipe_item_dicts = []
                        # In most cases: `num_output_items == 1`, and so this will simply equal `num_fuels_used`
                        num_recipes_needed = num_fuels_used / recipe.num_output_items
                        input_item_through: RecipeItem
                        for input_item_through in recipe.input_items_through.all():
                            num = num_recipes_needed * input_item_through.num_items
                            price = BazaarPriceChoice.BUY.get_price(input_item_through.item, bazaar_data)
                            if price is None:
                                bought_from = "not on the Bazaar"
                                price = 0
                            else:
                                bought_from = "bought from the Bazaar"
                            recipe_item_dicts.append({
                                'item': input_item_through.item,
                                'num': num,
                                'bought_from': bought_from,
                                'price': price,
                            })
                            fuel_cost += num * price

                        fuel_item_dicts.append({
                            'item': item,
                            'num': num_fuels_used,
                            'bought_from': "",
                            'price': 0,
                            'recipe_item_dicts': recipe_item_dicts,
                        })

            case _:
                fuel_cost = 0

        compacting_options = []
        for upgrade in minion_upgrades:
            if upgrade.types.filter(pk=MinionItemType.COMPACTOR.pk).exists():
                compacting_options.append(CompactingChoice.NORMAL)
            if upgrade.types.filter(pk=MinionItemType.SUPER_COMPACTOR.pk).exists():
                compacting_options.append(CompactingChoice.SUPER)

        shipping_component: AutomatedShippingComponent | None
        if shipping:
            # noinspection PyUnresolvedReferences
            shipping_component = shipping.automated_shipping
        else:
            shipping_component = None

        extra_storage_slots = 0
        if other_minion_items:
            try:
                storage_component: MinionStorageComponent = other_minion_items.get(storage__isnull=False).storage
                extra_storage_slots = storage_component.slots
            except MinionItem.DoesNotExist:
                pass

        personal_deletor_items_set = set(personal_deletor_items) if personal_deletor_items else set()

        minion_type_dicts = []
        for minion_type, minions in minion_type__and__minions__tuples:
            minion_items_for_minion_type = [
                minion_item for minion_item in all_minion_items
                if not minion_item.only_used_by or minion_type in minion_item.only_used_by
            ]
            can_use_fuel = fuel in minion_items_for_minion_type
            minion_item_types = set(
                item_type
                for minion_item in minion_items_for_minion_type
                for item_type in minion_item.types.all()
            )
            item_conversions_with_no_input_items: list[MinionItemConversion] = [
                item_conversion
                for item_type in minion_item_types
                for item_conversion in item_type.item_conversions_with_no_input_items
            ]

            produced_item__and__num__tuples: list[tuple[Item, int | float]] = [
                *[
                    (production_item.item, production_item.num_items)
                    for production_item in minion_type.production_items_through.all()],
                *[
                    (item_conversion.output_item, item_conversion.num_output_items)
                    for item_conversion in item_conversions_with_no_input_items
                ],
            ]
            produced_item__to__converted_item = {}
            for item_type in minion_item_types:
                for item, num in produced_item__and__num__tuples:
                    item_conversion_inputs = minion_item_conversion_input_cache.get(item=item,
                                                                                    for_minion_item_type=item_type)
                    if item_conversion_inputs:
                        # Assuming that each item has (at most) one minion item conversion
                        assert len(item_conversion_inputs) == 1
                        item_conversion_input = item_conversion_inputs[0]

                        item_conversion = item_conversion_input.item_conversion
                        output_item = item_conversion.output_item
                        # Assuming that all minion item conversions (with input items) have one input and output item
                        # (i.e. a 100% conversion)
                        assert item_conversion_input.num_items == item_conversion.num_output_items == 1
                        produced_item__to__converted_item[item] = output_item

            boost_multiplier = 1
            for minion_item in minion_items_for_minion_type:
                speed_booster: MinionSpeedBoosterComponent | None
                if speed_booster := getattr(minion_item, 'speed_booster', None):
                    boost_multiplier += speed_booster.boost_percentage_multiplier

            # The inferno minion has a special ability that boosts the speed of all inferno minions by 18%
            # for each minion (including if there's only one minion in total) up to a maximum of 180%
            if minion_type.short_name == "Inferno":
                boost_multiplier += min(num_minions * 0.18, 1.8)

            boosted_duration_seconds = boost_multiplier * duration_seconds

            minion_dicts = []
            for minion in minions:
                harvests = boosted_duration_seconds * minion.harvests_per_second
                total_storage_slots = minion.storage_slots + extra_storage_slots

                produced_item_dicts = []
                produced_items_profit = 0
                # "post conversion" as in after conversions have been made
                post_conversion_item_dicts = []
                post_conversion_items_profit = 0
                conversion_message_dicts = []
                # TODO: rename `item_` and `num_` back to `item` and `num` after having refactored out the code below
                for item_, base_num in produced_item__and__num__tuples:
                    num_ = base_num * harvests
                    price_, sold_to_, _overflow_priority = self.get__price__seller__and__overflow_priority(
                        item_, bazaar_price_choice, bazaar_data,
                    )
                    produced_items_profit += num_ * price_
                    produced_item_dicts.append({
                        'item': item_,
                        'num': num_,
                        'sold_to': sold_to_,
                        'price': price_,
                    })

                    converted_item = produced_item__to__converted_item.get(item_)
                    if converted_item:
                        conversion_message_dicts.append({
                            'item': item_,
                            'num': num_,
                            'converted_item': converted_item,
                            # For these item conversions, it's a 100% conversion (see the comment above)
                            'converted_num': num_,
                        })
                        item_ = converted_item

                    item_to_num = self.get_compacted_items(
                        {item_: num_}, compacting_options, recipe_item_cache,
                        conversion_message_dicts__out=conversion_message_dicts,
                    )
                    for item, num in item_to_num.items():
                        price, sold_to, overflow_priority = self.get__price__seller__and__overflow_priority(
                            item, bazaar_price_choice, bazaar_data,
                        )
                        post_conversion_items_profit += num * price
                        post_conversion_item_dicts.append({
                            'item': item,
                            'num': num,
                            # Assuming that all produced minion items stack up to 64 inside the minion
                            # (items like eggs or ender pearls should stack up to 16 (like normally) once harvested)
                            'num_storage_slots': ceil(num / 64),
                            'sold_to': sold_to,
                            'price': price,
                            'overflow_priority': overflow_priority,
                        })

                # Sort the items so that the ones with the highest priority to remain inside the minion's storage
                # are placed first, or - in other words - so that the ones overflowing (shipped/destroyed) first
                # are placed last
                post_conversion_item_dicts.sort(key=lambda item_dict: item_dict['overflow_priority'],
                                                reverse=True)
                harvested_item_dicts = []
                overflowing_item_dicts = []
                shipped_profit = 0
                storage_slots_used = 0
                for item_dict in post_conversion_item_dicts:
                    remaining_slots = total_storage_slots - storage_slots_used
                    item: Item = item_dict['item']
                    if shipping_component and item.npc_sell_price is not None:
                        shipped_price = shipping_component.npc_sell_price_multiplier * item.npc_sell_price
                        sold_to = "automated shipping"
                    else:
                        shipped_price = 0
                        sold_to = "destroyed due to lack of minion storage space"
                    overflowing_item_dict = {
                        **item_dict,
                        'price': shipped_price,
                        'sold_to': sold_to,
                    }

                    if remaining_slots <= 0:
                        overflowing_item_dicts.append(overflowing_item_dict)
                        shipped_profit += overflowing_item_dict['num'] * shipped_price
                        continue

                    slots_for_item = item_dict['num_storage_slots']
                    if slots_for_item <= remaining_slots:
                        storage_slots_used += slots_for_item
                        harvested_item_dicts.append(item_dict.copy())
                    else:
                        storage_slots_used += remaining_slots
                        num = item_dict['num']
                        # Assuming produced minion items stack up to 64 inside the minion, like the comment above
                        num_overflowed = max(num - remaining_slots * 64, 0)
                        num_harvested = num - num_overflowed
                        overflowing_item_dicts.append({
                            **overflowing_item_dict,
                            'num': num_overflowed,
                            'num_storage_slots': ceil(num_overflowed / 64),
                        })
                        shipped_profit += num_overflowed * shipped_price
                        harvested_item_dicts.append({
                            **item_dict,
                            'num': num_harvested,
                            'num_storage_slots': ceil(num_harvested / 64),
                        })

                deleted_item_dicts = []
                new_harvested_item_dicts = []
                for item_dict in harvested_item_dicts:
                    if item_dict['item'] in personal_deletor_items_set:
                        deleted_item_dicts.append(item_dict)
                    else:
                        new_harvested_item_dicts.append(item_dict)
                harvested_item_dicts = new_harvested_item_dicts

                harvested_profit = 0
                for item_dict in harvested_item_dicts:
                    harvested_profit += item_dict['num'] * item_dict['price']

                if can_use_fuel:
                    harvested_profit -= fuel_cost
                harvested_profit += shipped_profit

                minion_dicts.append({
                    'minion': minion,

                    'produced_item_dicts': produced_item_dicts,
                    'produced_items_profit': produced_items_profit,

                    'conversion_message_dicts': conversion_message_dicts,
                    'post_conversion_item_dicts': post_conversion_item_dicts,
                    'post_conversion_items_profit': post_conversion_items_profit,

                    'total_storage_slots': total_storage_slots,
                    'overflowing_item_dicts': overflowing_item_dicts,
                    'shipped_profit': shipped_profit,

                    'deleted_item_dicts': deleted_item_dicts,

                    'fuel_cost': -fuel_cost if can_use_fuel else 0,
                    # Deep copy, so that not all the minions use the same list and dict instances
                    'fuel_item_dicts': deepcopy(fuel_item_dicts) if can_use_fuel else [],

                    'harvested_item_dicts': harvested_item_dicts,
                    'harvested_profit': harvested_profit,
                })

            minion_type_dicts.append({
                'type': minion_type,
                'boost_multiplier': boost_multiplier,
                'minion_items_used': minion_items_for_minion_type,
                'minion_dicts': minion_dicts,
            })

        for minion_type_dict in minion_type_dicts:
            minion_type_dict['num_minions'] = num_minions
            if num_minions != 1:
                for minion_dict in minion_type_dict['minion_dicts']:
                    for num_value_key in (
                            'produced_items_profit', 'post_conversion_items_profit', 'total_storage_slots',
                            'shipped_profit', 'fuel_cost', 'harvested_profit'):
                        minion_dict[num_value_key] *= num_minions

                    for item_dict_key in (
                            'produced_item_dicts', 'conversion_message_dicts', 'post_conversion_item_dicts',
                            'overflowing_item_dicts', 'deleted_item_dicts', 'fuel_item_dicts', 'harvested_item_dicts'):
                        for item_dict in minion_dict[item_dict_key]:
                            item_dict['num'] *= num_minions

                    for item_dict_key in (
                            'post_conversion_item_dicts', 'overflowing_item_dicts', 'deleted_item_dicts',
                            'harvested_item_dicts'):
                        for item_dict in minion_dict[item_dict_key]:
                            item_dict['num_storage_slots'] *= num_minions

                    for conversion_message_dict in minion_dict['conversion_message_dicts']:
                        conversion_message_dict['converted_num'] *= num_minions

                    for fuel_item_dict in minion_dict['fuel_item_dicts']:
                        recipe_item_dict: dict
                        for recipe_item_dict in fuel_item_dict.get('recipe_item_dicts') or []:
                            recipe_item_dict['num'] *= num_minions

        def minion_type_dict_key(minion_type_dict: dict):
            if order_by_struct.is_tier:
                minion_dicts = minion_type_dict['minion_dicts']
                if order_by_struct.tier_index < len(minion_dicts):
                    minion_dict = minion_dicts[order_by_struct.tier_index]
                else:
                    minion_dict = minion_dicts[-1]
                return minion_dict['harvested_profit']
            else:
                return minion_type_dict['type'].name

        order_by_struct: TableOrderByStruct = self.query_params['order_by']
        minion_type_dicts.sort(key=minion_type_dict_key, reverse=order_by_struct.reverse)

        table_header_dicts = []
        for struct in MinionTableQueryForm.ORDER_BY_STRUCTS:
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

        return super().get_context_data(**{
            'table_header_dicts': table_header_dicts,
            'minion_type_dicts': minion_type_dicts,
            'automated_shipping_component': shipping_component,

            'current_query_params': self.request.GET,
            'query_params_not_on_form': {name: value for name, value in self.request.GET.items()
                                         if name not in MinionTableForm.base_fields},
            **kwargs,
        })

    @classmethod
    def get_compacted_items(cls, item_to_num: dict[Item, int | float], compacting_options: Iterable[CompactingChoice],
                            cache: RecipeItemCache,
                            *, conversion_message_dicts__out: list[dict]) -> dict[Item, int | float]:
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
                    # Assuming that each item has (at most) one compacting recipe of each kind (CompactingChoice)
                    assert len(input_items_through) == 1
                    input_item_through = input_items_through[0]

                    compacting_recipe = input_item_through.recipe
                    output_item = compacting_recipe.output_item

                    num_item_conversions = num // input_item_through.num_items
                    remaining_input_items = num % input_item_through.num_items
                    # Item conversions can only happen if there's enough to make at least 1
                    if num_item_conversions >= 1:
                        num_compacted_items = num_item_conversions * compacting_recipe.num_output_items
                        item_to_num[output_item] += num_compacted_items
                        item_to_num[item] = remaining_input_items
                        conversion_message_dicts__out.append({
                            'item': item,
                            'num': num - remaining_input_items,
                            'converted_item': output_item,
                            'converted_num': num_compacted_items,
                        })
                        queue.put((output_item, item_to_num[output_item]))
                        break

        return {
            item: num
            for item, num in item_to_num.items()
            if num > 0
        }

    @staticmethod
    def get__price__seller__and__overflow_priority(item: Item, bazaar_price_choice: BazaarPriceChoice, bazaar_data: dict
                                                   ) -> tuple[float, str, tuple[int, float]]:
        item_bazaar_price = bazaar_price_choice.get_price(item, bazaar_data)
        # The `overflow_priority` logic below is purely based on educated guessing
        match item_bazaar_price, item.npc_sell_price:
            case None, None:
                price, sold_to = 0, None
                # Unsellable items overflow last
                overflow_priority = (3, 0)
            case None, float():
                price, sold_to = item.npc_sell_price, "an NPC"
                # Items only sold to NPCs, and that have the lowest price, overflow first
                overflow_priority = (1, item.npc_sell_price)
            case float(), None:
                price, sold_to = item_bazaar_price, "the Bazaar"
                # Unsellable items (to an NPC) overflow last
                overflow_priority = (3, 0)
            case float(), float():
                if item_bazaar_price >= item.npc_sell_price:
                    price, sold_to = item_bazaar_price, "the Bazaar"
                else:
                    price, sold_to = item.npc_sell_price, "an NPC"
                # Items sold to NPCs and the Bazaar overflow second to last;
                # among these, the ones having the lowest NPC price overflow first
                overflow_priority = (2, item.npc_sell_price)
            case _:
                raise ValueError(f"Unexpected value types: {item_bazaar_price=} {item.npc_sell_price=}")

        # TODO: make `sold_to` an enum?
        return price, sold_to, overflow_priority
