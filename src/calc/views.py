from collections import defaultdict
from collections.abc import Iterable
from math import ceil
from queue import SimpleQueue

from django.db.models import Prefetch, QuerySet
from django.views.generic import TemplateView
from django.views.generic.edit import FormMixin

from SkyCalc.api_response_utils import BazaarPrice
from SkyCalc.deserializers.caching import MinionItemConversionInputCache, RecipeItemCache
from SkyCalc.models import JSONAPIResponseCache
from item.models import Item, Recipe, RecipeItem
from minion.models import (
    AutomatedShippingComponent, Minion, MinionItem, MinionItemConversion, MinionItemConversionInput, MinionItemType,
    MinionSpeedBoosterComponent,
    MinionStorageComponent, MinionType,
)
from util.view_utils import QueryParameterFormMixin
from .forms import MinionTableForm, MinionTableQueryForm, TableOrderByStruct

CompactingChoice = Recipe.CompactingChoice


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

    # TODO: implement storage + automated shipping
    def get_context_data(self, **kwargs):
        context_data = super().get_context_data(**kwargs)
        valid_form: MinionTableForm = context_data['form']
        if not valid_form.is_valid():
            # Use a form with default values to populate the table
            valid_form = MinionTableForm(data=self.get_initial())
            assert valid_form.is_valid()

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
        duration_seconds = 60 * 60 * valid_form.cleaned_data['duration_hours']
        bazaar_price: BazaarPrice = valid_form.cleaned_data['bazaar_price']

        minion_items = valid_form.get_all_minion_items(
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

        minion_upgrades: list[MinionItem] = [
            valid_form.cleaned_data[field_name]
            for field_name in ('upgrade_1', 'upgrade_2')
            if valid_form.cleaned_data[field_name]
        ]
        compacting_options = []
        for upgrade in minion_upgrades:
            if upgrade.types.filter(pk=MinionItemType.COMPACTOR.pk).exists():
                compacting_options.append(CompactingChoice.NORMAL)
            if upgrade.types.filter(pk=MinionItemType.SUPER_COMPACTOR.pk).exists():
                compacting_options.append(CompactingChoice.SUPER)

        shipping: MinionItem | None = valid_form.cleaned_data['automated_shipping']
        shipping_component: AutomatedShippingComponent | None
        if shipping:
            # noinspection PyUnresolvedReferences
            shipping_component = shipping.automated_shipping
        else:
            shipping_component = None

        extra_storage_slots = 0
        other_minion_items: QuerySet[MinionItem] | None = valid_form.cleaned_data['other_minion_items']
        if other_minion_items:
            try:
                storage_component: MinionStorageComponent = other_minion_items.get(storage__isnull=False).storage
                extra_storage_slots = storage_component.slots
            except MinionItem.DoesNotExist:
                pass

        recipe_item_cache = RecipeItemCache(
            queryset=RecipeItem.objects.select_related('item__tier', 'recipe__output_item__tier'),
        )
        minion_item_conversion_input_cache = MinionItemConversionInputCache(
            queryset=MinionItemConversionInput.objects.select_related('item__tier',
                                                                      'item_conversion__output_item__tier'),
        )
        minion_type_dicts = []
        for minion_type, minions in minion_type__and__minions__tuples:
            minion_items_for_minion_type = [
                minion_item for minion_item in minion_items
                if not minion_item.only_used_by or minion_type in minion_item.only_used_by
            ]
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
            for item_type in minion_item_types:
                for i, (item, num) in enumerate(produced_item__and__num__tuples):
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
                        produced_item__and__num__tuples[i] = (output_item, num)

            boost_multiplier = 1
            for minion_item in minion_items_for_minion_type:
                speed_booster: MinionSpeedBoosterComponent | None
                if speed_booster := getattr(minion_item, 'speed_booster', None):
                    boost_multiplier += speed_booster.boost_percentage_multiplier
            boosted_duration_seconds = boost_multiplier * duration_seconds

            minion_dicts = []
            for minion in minions:
                harvests = boosted_duration_seconds * minion.harvests_per_second
                total_storage_slots = minion.storage_slots + extra_storage_slots

                net_item_dicts = []
                net_profit = 0
                # TODO: rename `item_` and `num_` back to `item` and `num` after having refactored out the code below
                for item_, base_num in produced_item__and__num__tuples:
                    num_ = base_num * harvests

                    compacted_item_to_num = self.get_compacted_items({item_: num_}, compacting_options,
                                                                     recipe_item_cache)
                    for item, num in compacted_item_to_num.items():
                        item_bazaar_price = bazaar_price.get_price(item, bazaar_data)
                        # The `shipping_priority` logic below is purely based on educated guessing
                        match item_bazaar_price, item.npc_sell_price:
                            case None, None:
                                price, sold_to = 0, None
                                # Unsellable items are shipped last
                                shipping_priority = (3, 0)
                            case None, float():
                                price, sold_to = item.npc_sell_price, "an NPC"
                                # Items only sold to NPCs, and that have the lowest price, are shipped first
                                shipping_priority = (1, item.npc_sell_price)
                            case float(), None:
                                price, sold_to = item_bazaar_price, "the Bazaar"
                                # Unsellable items (to an NPC) are shipped last
                                shipping_priority = (3, 0)
                            case float(), float():
                                if item_bazaar_price >= item.npc_sell_price:
                                    price, sold_to = item_bazaar_price, "the Bazaar"
                                else:
                                    price, sold_to = item.npc_sell_price, "an NPC"
                                # Items sold to NPCs and the bazaar are shipped second to last;
                                # among these, the ones having the lowest NPC price are shipped first
                                shipping_priority = (2, item.npc_sell_price)
                            case _:
                                raise ValueError(f"Unexpected value types: {item_bazaar_price=} {item.npc_sell_price=}")

                        net_profit += num * price
                        net_item_dicts.append({
                            'item': item,
                            'num': num,
                            # Assuming that all produced minion items stack up to 64 inside the minion
                            # (items like eggs or ender pearls should stack up to 16 (like normally) once harvested)
                            'num_storage_slots': ceil(num / 64),
                            'sold_to': sold_to,
                            'price': price,
                            'shipping_priority': shipping_priority,
                        })

                # Sort the items so that the ones with the highest priority to remain inside the minion's storage
                # are placed first, or - in other words - so that the ones shipped/destroyed first are placed last
                net_item_dicts.sort(key=lambda item_dict: item_dict['shipping_priority'],
                                    reverse=True)
                harvested_item_dicts = []
                shipped_item_dicts = []
                storage_slots_used = 0
                for item_dict in net_item_dicts:
                    remaining_slots = total_storage_slots - storage_slots_used
                    item: Item = item_dict['item']
                    if shipping_component and item.npc_sell_price is not None:
                        shipped_price = shipping_component.npc_sell_price_multiplier * item.npc_sell_price
                        sold_to = (f"automated shipping"
                                   f" ({shipping_component.npc_sell_price_percentage_display} of NPC price)")
                    else:
                        shipped_price = 0
                        sold_to = "destroyed due to lack of minion storage space"
                    shipped_item_dict = {
                        **item_dict,
                        'price': shipped_price,
                        'sold_to': sold_to,
                    }

                    if remaining_slots <= 0:
                        shipped_item_dicts.append(shipped_item_dict)
                        continue

                    slots_for_item = item_dict['num_storage_slots']
                    if slots_for_item <= remaining_slots:
                        storage_slots_used += slots_for_item
                        harvested_item_dicts.append(item_dict.copy())
                    else:
                        storage_slots_used += remaining_slots
                        num = item_dict['num']
                        # Assuming produced minion items stack up to 64 inside the minion, like the comment above
                        num_shipped = min(num - remaining_slots * 64, 0)
                        num_harvested = num - num_shipped
                        shipped_item_dicts.append({
                            **shipped_item_dict,
                            'num': num_shipped,
                        })
                        harvested_item_dicts.append({
                            **item_dict,
                            'num': num_harvested,
                        })

                gross_profit = 0

                minion_dicts.append({
                    'minion': minion,
                    'net_profit': net_profit,
                    'gross_profit': gross_profit,
                    'net_item_dicts': net_item_dicts,
                })

            minion_type_dicts.append({
                'type': minion_type,
                'boost_multiplier': boost_multiplier,
                'minion_items_used': minion_items_for_minion_type,
                'minion_dicts': minion_dicts,
            })

        def minion_type_dict_key(minion_type_dict: dict):
            if order_by_struct.is_tier:
                minion_dicts = minion_type_dict['minion_dicts']
                if order_by_struct.tier_index < len(minion_dicts):
                    minion_dict = minion_dicts[order_by_struct.tier_index]
                else:
                    minion_dict = minion_dicts[-1]
                return minion_dict['gross_profit']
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
            'current_query_params': self.request.GET,

            'query_params_not_on_form': {name: value for name, value in self.request.GET.items()
                                         if name not in MinionTableForm.base_fields},
            **kwargs,
        })

    @classmethod
    def get_compacted_items(cls, item_to_num: dict[Item, int | float], compacting_options: Iterable[CompactingChoice],
                            cache: RecipeItemCache) -> dict[Item, int | float]:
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
                        queue.put((output_item, item_to_num[output_item]))
                        break

        return {
            item: num
            for item, num in item_to_num.items()
            if num > 0
        }
