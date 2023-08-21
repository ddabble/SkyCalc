from collections import defaultdict
from collections.abc import Iterable
from queue import SimpleQueue

from django.db.models import QuerySet
from django.views.generic import TemplateView
from django.views.generic.edit import FormMixin

from SkyCalc.api_response_utils import BazaarPrice
from SkyCalc.models import JSONAPIResponseCache
from item.models import Item, Recipe
from minion.models import Minion, MinionItem, MinionItemType, MinionSpeedBoosterComponent, MinionType
from util.view_utils import QueryParameterFormMixin
from .forms import MinionTableForm, MinionTableQueryForm

CompactingChoice = Recipe.CompactingChoice


# TODO: having Compactor + SC3000 is only valid if the normal-compacted items can be super-compacted
#       (which is the case for e.g. Wheat, Melon and Coal Minion) (are there any minions for which this is not the case??)
class MinionTableView(QueryParameterFormMixin, FormMixin, TemplateView):
    form_class = MinionTableForm
    query_param_form_class = MinionTableQueryForm
    ignore_params_not_on_form = True
    template_name = 'calc/minion_table.html'

    def get_initial(self):
        initial = {}
        for field_name, field in MinionTableForm.base_fields.items():
            if field.required:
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

        listed_minion_tiers = MinionTableQueryForm.LISTED_MINION_TIERS
        listed_minion_tiers_set = set(listed_minion_tiers)

        minions = Minion.objects.default_order_by().select_related('type', 'item_ptr__tier')
        minion_types = (MinionType.objects.default_order_by()
                        .prefetch_minions(minion_queryset=minions)
                        .prefetch_related('production_items_through__item'))
        minion_type: MinionType
        minion: Minion
        minion_type__and__minions__tuples = [
            (
                minion_type,
                [minion for minion in minion_type.minions.all()
                 if minion.tier in listed_minion_tiers_set],
            )
            for minion_type in minion_types
        ]

        bazaar_data: dict = JSONAPIResponseCache.HYPIXEL_BAZAAR_API.response
        duration_seconds = 60 * 60 * valid_form.cleaned_data['duration_hours']
        bazaar_price: BazaarPrice = valid_form.cleaned_data['bazaar_price']

        minion_items: QuerySet[MinionItem] = (
            valid_form.get_all_minion_items_queryset()
            .select_related(
                'item_ptr',
                *MinionItem.RELATED_FIELDS,
            ).prefetch_related('types__only_used_by')
        )
        boost_multiplier = 1
        for minion_item in minion_items:
            speed_booster: MinionSpeedBoosterComponent | None
            if speed_booster := getattr(minion_item, 'speed_booster', None):
                boost_multiplier += speed_booster.boost_percentage_multiplier
        boosted_duration_seconds = boost_multiplier * duration_seconds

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

        minion_type_dicts = []
        for minion_type, minions in minion_type__and__minions__tuples:
            minion_items_for_minion_type = [
                minion_item for minion_item in minion_items
                if minion_type in minion_item.only_used_by
            ]

            production_items = minion_type.production_items_through.all()
            minion_dicts = []
            for minion in minions:
                item_dicts = []
                profit = 0
                for production_item in production_items:
                    item: Item = production_item.item
                    harvests = boosted_duration_seconds * minion.harvests_per_second * production_item.num_items

                    compacted_item_to_num = self.get_compacted_items({item: harvests}, compacting_options)
                    for item, harvests in compacted_item_to_num.items():
                        item_bazaar_price = bazaar_price.get_price(item, bazaar_data)
                        match item_bazaar_price, item.npc_sell_price:
                            case None, None:
                                price, sold_to = 0, None
                            case None, float():
                                price, sold_to = item.npc_sell_price, "an NPC"
                            case float(), None:
                                price, sold_to = item_bazaar_price, "the Bazaar"
                            case float(), float():
                                if item_bazaar_price >= item.npc_sell_price:
                                    price, sold_to = item_bazaar_price, "the Bazaar"
                                else:
                                    price, sold_to = item.npc_sell_price, "an NPC"
                            case _:
                                raise ValueError(f"Unexpected value types: {item_bazaar_price=} {item.npc_sell_price=}")

                        profit += price * harvests
                        item_dicts.append({
                            'item': item,
                            'num': harvests,
                            'sold_to': sold_to,
                            'price': price,
                        })

                minion_dicts.append({
                    'minion': minion,
                    'profit': profit,
                    'item_dicts': item_dicts,
                })

            minion_type_dicts.append({
                'type': minion_type,
                'minion_dicts': minion_dicts,
            })

        return super().get_context_data(**{
            'listed_minion_tiers': listed_minion_tiers,
            'minion_type_dicts': minion_type_dicts,
            'current_query_params': self.request.GET,

            'query_params_not_on_form': {name: value for name, value in self.request.GET.items()
                                         if name not in MinionTableForm.base_fields},
            **kwargs,
        })

    @classmethod
    def get_compacted_items(cls, item_to_num: dict[Item, int | float],
                            compacting_options: Iterable[CompactingChoice]) -> dict[Item, int | float]:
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
                compacting_recipe: Recipe | None = (
                    Recipe.objects.filter(compacting=compacting_choice, input_items=item).distinct()
                    # Assuming that each item has at most one compacting recipe of each kind (CompactingChoice)
                    .first()
                )
                if compacting_recipe:
                    # Assuming that all compacting recipes have only one input item
                    input_item_through = compacting_recipe.input_items_through.get()
                    output_item = compacting_recipe.output_item

                    num_item_conversions = num // input_item_through.num_items
                    remaining_input_items = num % input_item_through.num_items

                    if num_item_conversions > 0:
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
