from collections import defaultdict
from functools import cache

from django import forms
from django.db.models import QuerySet

from SkyCalc.api_response_utils import BazaarPrice
from SkyCalc.widgets import SemanticSearchableSelect, SemanticSelect, SemanticSelectMultiple
from minion.models import MinionItem, MinionItemType


class MinionTableForm(forms.Form):
    MINION_ITEM_FIELD_NAMES = ('fuel', 'automated_shipping', 'upgrade_1', 'upgrade_2', 'other_minion_items')

    duration_hours = forms.IntegerField(min_value=0, initial=24, label="Duration (hours)")
    fuel = forms.ModelChoiceField(
        MinionItem.objects.filter(minion_fuel__isnull=False).order_by('speed_booster__boost_percentage'),
        required=False,
        blank=True,
        widget=SemanticSearchableSelect(clearable=True, empty_label="None"),
    )
    automated_shipping = forms.ModelChoiceField(
        MinionItem.objects.filter(automated_shipping__isnull=False)
        .order_by('automated_shipping__npc_sell_price_percentage'),
        required=False,
        blank=True,
        widget=SemanticSelect(clearable=True, empty_label="None"),
    )
    upgrade_1 = forms.ModelChoiceField(
        MinionItem.objects.filter(minion_upgrade__isnull=False),
        required=False,
        blank=True,
        label="Minion upgrade slot 1",
        widget=SemanticSearchableSelect(clearable=True, empty_label="None"),
    )
    upgrade_2 = forms.ModelChoiceField(
        MinionItem.objects.filter(minion_upgrade__isnull=False),
        required=False,
        blank=True,
        label="Minion upgrade slot 2",
        widget=SemanticSearchableSelect(clearable=True, empty_label="None"),
    )
    other_minion_items = forms.ModelMultipleChoiceField(
        MinionItem.objects.filter(minion_fuel=None, automated_shipping=None, minion_upgrade=None),
        required=False,
        blank=True,
        widget=SemanticSelectMultiple(clearable=True, empty_label="None"),
    )
    # schorched_power_crystal = forms.BooleanField()
    player_will_be_present = forms.BooleanField(
        required=False,
        initial=False,
        label="Player is present (AFK) on the island",
        help_text="This determines whether items requiring the player to be present on the island take effect or not."
                  " Examples include minion crystals, pets, a beacon, etc.",
    )

    bazaar_price = forms.TypedChoiceField(
        choices=BazaarPrice.choices,
        coerce=BazaarPrice,
        initial=BazaarPrice.BUY,
        # TODO: make this into a radio menu?
        widget=SemanticSelect,
    )

    def clean(self):
        cleaned_data = super().clean()
        all_minion_items: QuerySet[MinionItem] = (
            self.get_all_minion_items_queryset()
            .select_related('item_ptr').prefetch_related('types__only_used_by')
        )

        minion_item_type__to__minion_items: defaultdict[MinionItemType, list[MinionItem]] = defaultdict(list)
        for minion_item in all_minion_items:
            for item_type in minion_item.types.all():
                minion_item_type__to__minion_items[item_type].append(minion_item)

        for item_type, minion_items in minion_item_type__to__minion_items.items():
            if len(minion_items) > item_type.max_simultaneously_present:
                self.add_error(None, forms.ValidationError(
                    "The items %(items)s cannot all be used simultaneously,"
                    " as their type (%(item_type)s) does not allow more than %(num)s to be present.",
                    code='too_many_minion_items_of_type',
                    params={
                        'items': f"[{', '.join(map(str, minion_items))}]",
                        'item_type': item_type,
                        'num': item_type.max_simultaneously_present,
                    },
                ))

        return cleaned_data

    def get_all_minion_items(self) -> list[MinionItem]:
        minion_items = []
        for field_name in self.MINION_ITEM_FIELD_NAMES:
            minion_item: MinionItem | QuerySet[MinionItem] | None = self.cleaned_data.get(field_name)
            match minion_item:
                case MinionItem():
                    minion_items.append(minion_item)
                case QuerySet():
                    minion_items.extend(minion_item.all())
        return minion_items

    def get_all_minion_items_queryset(self) -> QuerySet[MinionItem]:
        minion_item_pks = [item.pk for item in self.get_all_minion_items()]
        return MinionItem.objects.filter(pk__in=minion_item_pks)


class MinionTableQueryForm(forms.Form):
    LISTED_MINION_TIERS = [1, 3, 5, 7, 9, 11, 12]
    ORDER_BY_BASE_VALUES = [
        'minion',
        *(f'T{tier}' for tier in LISTED_MINION_TIERS)
    ]

    order_by: forms.ChoiceField

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        order_by_choices = []
        for base_value in self.ORDER_BY_BASE_VALUES:
            order_by_choices.append((base_value, base_value))
            order_by_choices.append((f'-{base_value}', f"{base_value}, reversed"))
        self.fields['order_by'] = forms.ChoiceField(
            required=False,
            choices=order_by_choices,
            initial='minion',
        )
