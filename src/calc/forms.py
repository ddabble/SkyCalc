import dataclasses
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Final, Optional, Self, override

from django import forms
from django.db.models import Q, QuerySet, TextChoices
from django.utils.safestring import mark_safe

from SkyCalc.api_response_utils import BazaarPriceChoice
from SkyCalc.widgets import SemanticSearchableSelect, SemanticSearchableSelectMultiple, SemanticSelect
from item.formfields import ItemMultipleChoiceField
from item.models import Item, Recipe
from item.templatetags.item_tags import item_text
from minion.models import MinionItem, MinionItemType
from user.models import User
from util.color_utils import MinecraftColor
from util.misc_utils import copy_with_attrs
from util.templatetags.html_tags import anchor_tag, colored_text
from util.templatetags.math_tags import romanize
from .formfields import MinionItemChoiceField, MinionItemMultipleChoiceField

CompactingChoice = Recipe.CompactingChoice


class MinionTableForm(forms.Form):
    class FuelCostChoice(TextChoices):
        DONT_USE = 'no', "Don't use"
        BAZAAR = 'bz', "Use Bazaar price"
        RECIPE_BAZAAR = 'rb', "Use Bazaar price of its recipe's input items"

    MINION_ITEM_FIELD_NAMES: Final = ('fuel', 'automated_shipping', 'upgrade_1', 'upgrade_2', 'other_minion_items')

    duration_hours = forms.IntegerField(min_value=0, initial=24, label="Duration (hours)")
    num_minions = forms.IntegerField(min_value=0, initial=1, label="Number of minions")
    fuel = MinionItemChoiceField(
        MinionItem.objects.filter(minion_fuel__isnull=False)
        .order_by('speed_booster__boost_percentage').select_related(
            'item_ptr__tier', 'consumable', 'speed_booster',
            'minion_fuel__consumable', 'minion_fuel__speed_booster',
        ),
        required=False,
        blank=True,
        widget=SemanticSearchableSelect(clearable=True, empty_label="None"),
        label_suffix_for_instance=(lambda minion_item: colored_text(
            mark_safe(f" [boost: <b>{minion_item.minion_fuel.boost_percentage_display}</b>,"
                      f" duration: <b>{minion_item.minion_fuel.duration_display}</b>]"),
            MinecraftColor.GRAY.color_hex,
            tag="i",
        )),
    )
    fuel_cost = forms.TypedChoiceField(
        required=False,
        choices=FuelCostChoice.choices,
        coerce=FuelCostChoice,
        initial=FuelCostChoice.DONT_USE,
        # TODO: make this into a radio menu?
        label="Use fuel cost in calculation",
        help_text="This includes the cost of all consumable items selected in the fields below.",
        widget=SemanticSelect,
    )
    automated_shipping = MinionItemChoiceField(
        MinionItem.objects.filter(automated_shipping__isnull=False)
        .order_by('automated_shipping__npc_sell_price_percentage').select_related(
            'item_ptr__tier', 'automated_shipping',
        ),
        required=False,
        blank=True,
        widget=SemanticSelect(clearable=True, empty_label="None"),
        label_suffix_for_instance=(lambda minion_item: colored_text(
            mark_safe(f" [<b>{minion_item.automated_shipping.npc_sell_price_percentage_display}</b>"
                      " of NPC sell price]"),
            MinecraftColor.GRAY.color_hex,
            tag="i",
        )),
    )
    upgrade_1 = MinionItemChoiceField(
        MinionItem.objects.filter(minion_upgrade__isnull=False).select_related('item_ptr__tier'),
        required=False,
        blank=True,
        label="Minion upgrade slot 1",
        widget=SemanticSearchableSelect(clearable=True, empty_label="None"),
    )
    upgrade_2 = copy_with_attrs(upgrade_1, label="Minion upgrade slot 2")
    other_minion_items = MinionItemMultipleChoiceField(
        MinionItem.objects.filter(minion_fuel=None, automated_shipping=None, minion_upgrade=None)
        .select_related('item_ptr__tier'),
        required=False,
        blank=True,
        widget=SemanticSearchableSelectMultiple(clearable=True, empty_label="None"),
    )
    player_is_present = forms.BooleanField(
        required=False,
        initial=False,
        label="Player is present (AFK) on the island",
        help_text="This determines whether items requiring the player to be present on the island take effect or not."
                  " Examples include minion crystals, and pets.",
    )

    _MINION_PRODUCED_ITEMS_QUERY: Final = (
            Q(minion_types_produced_by_through__isnull=False)
            | Q(minion_item_conversions_this_is_an_output_for__isnull=False)
    )
    personal_deletor_items = ItemMultipleChoiceField(
        Item.objects.filter(
            _MINION_PRODUCED_ITEMS_QUERY
            | Q(recipes_this_is_an_output_for__input_items__in=Item.objects.filter(_MINION_PRODUCED_ITEMS_QUERY),
                recipes_this_is_an_output_for__compacting__in=[CompactingChoice.NORMAL, CompactingChoice.SUPER])
        ).distinct().order_by('name').select_related('tier'),
        required=False,
        blank=True,
        widget=SemanticSearchableSelectMultiple(clearable=True, empty_label="None"),
    )

    bazaar_price = forms.TypedChoiceField(
        choices=BazaarPriceChoice.choices,
        coerce=BazaarPriceChoice,
        initial=BazaarPriceChoice.BUY,
        # TODO: make this into a radio menu?
        widget=SemanticSelect,
    )

    @override
    def __init__(self, *args, request_user: User, **kwargs):
        self.request_user = request_user
        super().__init__(*args, **kwargs)

    @override
    def clean(self):
        cleaned_data = super().clean()
        all_minion_items = self.get_all_minion_items(
            new_base_queryset=MinionItem.objects.select_related('item_ptr').prefetch_related('types__only_used_by'),
        )

        minion_item_type__to__minion_items: defaultdict[MinionItemType, list[MinionItem]] = defaultdict(list)
        for minion_item in all_minion_items:
            for item_type in minion_item.types.all():
                minion_item_type__to__minion_items[item_type].append(minion_item)
        # noinspection PyTypeChecker
        minion_item_types: set[MinionItemType] = minion_item_type__to__minion_items.keys()

        for item_type, minion_items in minion_item_type__to__minion_items.items():
            if len(minion_items) > item_type.max_simultaneously_present:
                minion_item_links = [item_text(minion_item.item_ptr) for minion_item in minion_items]
                item_type_link = (anchor_tag(item_type.get_absolute_url(), item_type)
                                  if self.request_user.is_staff else str(item_type))
                self.add_error(None, forms.ValidationError(
                    mark_safe(
                        f"The items [{", ".join(minion_item_links)}] cannot all be used simultaneously,"
                        f" as their type ({item_type_link}) does not allow more than"
                        f" {item_type.max_simultaneously_present} to be present."
                    ),
                    code='too_many_minion_items_of_type',
                    # Cannot use the `params` arg, as it would change the passed `mark_safe()` message
                    # into a regular `str`
                ))

        self.clean_beacons_and_power_crystals(minion_item_types)

        return cleaned_data

    def get_all_minion_items(self, *, new_base_queryset: QuerySet[MinionItem] = None) -> list[MinionItem]:
        """
        :param new_base_queryset: Re-query all the minion items from the database using this queryset,
               so that e.g. related fields can be prefetched.

        :return: All submitted minion items, in the same order as they appear on the form.
        """
        minion_items = []
        for field_name in self.MINION_ITEM_FIELD_NAMES:
            minion_item: MinionItem | QuerySet[MinionItem] | None = self.cleaned_data.get(field_name)
            match minion_item:
                case MinionItem():
                    minion_items.append(minion_item)
                case QuerySet():
                    minion_items.extend(minion_item.all())

        if new_base_queryset:
            minion_item_pks = [minion_item.pk for minion_item in minion_items]
            pk__to__new_minion_item = {
                new_minion_item.pk: new_minion_item
                for new_minion_item in new_base_queryset.filter(pk__in=minion_item_pks)
            }
            # DEV: Make sure to preserve duplicates (e.g. having two Flycatchers as minion upgrades for twice the boost)
            minion_items = [
                pk__to__new_minion_item[minion_item.pk]
                for minion_item in minion_items
            ]

        return minion_items

    @staticmethod
    def clean_beacons_and_power_crystals(minion_item_types: set[MinionItemType]) -> None:
        beacon_selected = MinionItemType.BEACON in minion_item_types
        power_crystal_selected = MinionItemType.POWER_CRYSTAL in minion_item_types
        match beacon_selected, power_crystal_selected:
            case (False, False) | (True, True):
                pass
            case (False, True):
                raise forms.ValidationError(
                    "Cannot select a power crystal without also selecting a beacon.",
                    code='power_crystal_without_beacon',
                )
            case (True, False):
                raise forms.ValidationError(
                    "Cannot select a beacon without also selecting a power crystal.",
                    code='beacon_without_power_crystal',
                )


@dataclass(kw_only=True)
class TableOrderByStruct:
    value: str
    label: str
    reverse: bool = None
    tier_index: int = None
    tier_value: int = None

    @property
    def is_tier(self) -> bool:
        return self.tier_value is not None

    @property
    def url_query_value(self) -> str:
        return f'-{self.value}' if self.reverse else self.value

    @property
    def default_url_query_value(self) -> str:
        default_struct = self.with_reverse(self.is_tier)
        return default_struct.url_query_value

    def with_reverse(self, reverse: bool) -> Self:
        struct_copy = dataclasses.replace(self)
        struct_copy.reverse = reverse
        return struct_copy

    @staticmethod
    def get_choices(structs: Iterable['TableOrderByStruct']) -> list[tuple[str, str]]:
        choices = []
        for struct in structs:
            choices.append((struct.value, struct.label))
            choices.append((f'-{struct.value}', f"{struct.label}, reversed"))
        return choices

    @staticmethod
    def get_coerce_func(structs: Iterable['TableOrderByStruct']) -> Callable[[str], Optional['TableOrderByStruct']]:
        def coerce_func(uncleaned_value: str):
            reverse = uncleaned_value.startswith('-')
            value = uncleaned_value.removeprefix('-')

            for struct in structs:
                if struct.value == value:
                    return struct.with_reverse(reverse)
            return None

        return coerce_func


class MinionTableQueryForm(forms.Form):
    MINION_ORDER_BY_STRUCT: Final = TableOrderByStruct(value='minion', label="Minion")
    TIER_ORDER_BY_STRUCTS: Final = tuple(
        TableOrderByStruct(
            value=f'T{tier}',
            label=f"Tier {"XI/" if tier == 12 else ""}{romanize(tier)}",
            tier_index=i,
            tier_value=tier,
        )
        for i, tier in enumerate([1, 3, 5, 7, 9, 11, 12])
    )
    ORDER_BY_STRUCTS: Final = (MINION_ORDER_BY_STRUCT, *TIER_ORDER_BY_STRUCTS)

    order_by = forms.TypedChoiceField(
        required=False,
        choices=TableOrderByStruct.get_choices(ORDER_BY_STRUCTS),
        initial='minion',
        coerce=TableOrderByStruct.get_coerce_func(ORDER_BY_STRUCTS),
    )
