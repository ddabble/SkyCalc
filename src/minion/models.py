import re
from datetime import timedelta
from functools import cached_property
from typing import Final, Self, override

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Prefetch
from roman import toRoman
from simple_history.models import HistoricalRecords

from item.models import Item, ItemConversionBase, ItemConversionThroughBase
from util.admin_utils import url_to_admin_change_form
from util.datetime_utils import verbosify_duration
from util.misc_utils import standard_format_number
from util.model_utils import CachedModelInstanceDescriptor


class MinionTypeQuerySet(models.QuerySet):

    def default_order_by(self) -> Self:
        return self.order_by('name')

    def prefetch_minions(self, *, minion_queryset=None, minions_attr_name: str = None) -> Self:
        """
        Returns a ``QuerySet`` where all the minion types' minions have been prefetched
        and can be accessed through the attribute with the same name as ``minions_attr_name``
        (or simply the default attr name ``minions`` if not given).
        """
        if minion_queryset is None:
            minion_queryset = Minion.objects.default_order_by()
        return self.prefetch_related(
            Prefetch('minions', queryset=minion_queryset, to_attr=minions_attr_name)
        )


class MinionType(models.Model):
    id = models.CharField(primary_key=True, max_length=64, verbose_name="ID",
                          help_text="The 'generator' field from Hypixel's items API.")
    name = models.CharField(max_length=100, verbose_name="name",
                            help_text="The 'name' field from Hypixel's items API, with the tier removed.")
    production_items = models.ManyToManyField(
        to=Item,
        through='MinionProductionItem',
        related_name='minion_types_produced_by',
        verbose_name="production items",
    )

    objects = MinionTypeQuerySet.as_manager()

    # TODO:
    # history = HistoricalRecords(m2m_fields=[production_items])

    @override
    def __str__(self):
        return self.name

    @property
    def short_name(self) -> str:
        return self.name.removesuffix("Minion").rstrip()

    def get_absolute_url(self):
        return url_to_admin_change_form(self)

    @staticmethod
    def get_name_from_item_name(item_name: str) -> str:
        tier_regex = re.compile(r" [IVX]+$")
        if not tier_regex.search(item_name):
            raise ValueError(f"The item name {item_name} was not of the expected format.")
        return tier_regex.sub("", item_name)


class MinionProductionItem(ItemConversionThroughBase):
    num_items = ItemConversionThroughBase.get_num_items_field(
        field=models.FloatField,
    )
    item = ItemConversionThroughBase.get_item_field(
        related_name='minion_types_produced_by_through',
    )
    minion_type = models.ForeignKey(
        to=MinionType,
        on_delete=models.CASCADE,
        related_name='production_items_through',
        verbose_name="minion type",
    )

    history = HistoricalRecords()

    class Meta:
        constraints = (
            models.UniqueConstraint(fields=('item', 'minion_type'), name="%(class)s_unique_item_per_minion_type"),
        )

    @override
    def __str__(self):
        return f"{self.num_items_string} produced by {self.minion_type}"

    def get_absolute_url(self):
        return url_to_admin_change_form(self.minion_type)


class MinionQuerySet(models.QuerySet):

    def default_order_by(self) -> Self:
        return self.order_by('type__name', 'tier')


class Minion(models.Model):
    item_ptr = models.OneToOneField(
        primary_key=True,
        to=Item,
        on_delete=models.CASCADE,
        related_name='minion',
        verbose_name="item pointer",
    )
    type = models.ForeignKey(
        to=MinionType,
        on_delete=models.CASCADE,
        related_name='minions',
        verbose_name="type",
    )
    tier = models.PositiveIntegerField(validators=[MinValueValidator(1), MaxValueValidator(12)], verbose_name="tier",
                                       help_text="The 'generator_tier' field from Hypixel's items API.")
    # `null=True` so that the API deserializers can create objects without knowing this
    cooldown_seconds = models.FloatField(null=True, validators=[MinValueValidator(0.1)],
                                         verbose_name="time between actions", help_text="The unit is seconds.")
    # `null=True` so that the API deserializers can create objects without knowing this
    storage = models.PositiveIntegerField(null=True, validators=[MinValueValidator(64), MaxValueValidator(960)],
                                          verbose_name="max storage")

    objects = MinionQuerySet.as_manager()
    history = HistoricalRecords()

    class Meta:
        constraints = (
            models.UniqueConstraint(fields=('tier', 'type'), name="%(class)s_unique_tier_per_minion_type"),
        )

    @override
    def __str__(self):
        return self.name

    @property
    def name(self) -> str:
        return f"{self.type} {toRoman(self.tier)}"

    @property
    def cooldown_display(self) -> str:
        return f"{standard_format_number(self.cooldown_seconds)}s"

    @property
    def harvests_per_second(self) -> float:
        # Every harvest consists of 2 actions: resource generation, followed by harvesting
        return 1 / (2 * self.cooldown_seconds)

    @property
    def storage_slots(self) -> int:
        return self.storage // 64

    def get_absolute_url(self):
        return url_to_admin_change_form(self)


class MinionItemType(models.Model):
    name = models.CharField(max_length=100, unique=True, verbose_name="name")
    only_used_by = models.ManyToManyField(
        to=MinionType,
        blank=True,
        related_name='exclusive_minion_item_types',
        verbose_name="only used by",
        help_text="If set, minion items of this type can only be used by minions of the set types."
                  " Otherwise, they can be used by minions of all types.",
    )
    shared_by_all_minions = models.BooleanField(
        default=False,
        verbose_name="shared by all minions",
        help_text="Whether items of this type are shared between all minions, or if one is required per minion."
                  " E.g. beacons and minion crystals are shared, but minion upgrades and storage are not.",
    )
    max_simultaneously_present = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
        verbose_name="max number simultaneously present",
        help_text="How many items of this type can be simultaneously present for each minion."
                  " E.g. 1 for fuels, pets or beacons, and 2 for minion upgrades.",
    )
    requires_presence = models.BooleanField(
        default=False,
        verbose_name="requires player presence",
        help_text="Whether items of this type requires that the player is online and on their island"
                  " for the items to take effect.",
    )

    history = HistoricalRecords(m2m_fields=[only_used_by])

    COMPACTOR: Final[Self] = CachedModelInstanceDescriptor(name='Compactor')
    SUPER_COMPACTOR: Final[Self] = CachedModelInstanceDescriptor(name='Super Compactor')

    BEACON: Final[Self] = CachedModelInstanceDescriptor(name='Beacon')
    POWER_CRYSTAL: Final[Self] = CachedModelInstanceDescriptor(name='Power Crystal')

    @override
    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return url_to_admin_change_form(self)

    # def apply_effects(self, minion, existing_generated_items, ...):
    # TODO: Diamond Spreading: 10%; Potato Spreading: 5%
    # TODO: Solar Panel has different speed boost depending of player presence
    #       (https://hypixel-skyblock.fandom.com/wiki/Solar_Panel#Day_Saver)
    # TODO: Berberis Fuel Injector produces 1 Lush Berberis per 5 minutes
    #       (https://hypixel.net/threads/whats-the-berberis-fuel-injector-chance-to-create-lush-berberis.5411699/#post-38431768)
    # TODO: Inferno fuel replaces 4/5 of items with a specialty item
    # TODO: Legendary inferno fuel leaves behind one Hypergolic Ionized Ceramics


class MinionItem(models.Model):
    """A model for all :class:`Item` objects that affect minions in some way."""
    RELATED_FIELDS: Final = ('consumable', 'speed_booster', 'minion_fuel', 'automated_shipping', 'minion_upgrade')

    item_ptr = models.OneToOneField(
        primary_key=True,
        to=Item,
        on_delete=models.CASCADE,
        related_name='minion_item',
        verbose_name="item pointer",
    )
    types = models.ManyToManyField(
        to=MinionItemType,
        related_name='minion_items',
        verbose_name="types",
        help_text="Only one type is normally selected. However, items like the Dwarven Super Compactor would naturally"
                  " select e.g. Smelter *and* Super Compactor."
                  " If any of the selected types have conflicting attributes, only the most restrictive attributes"
                  " are applied to this item.",
    )

    history = HistoricalRecords(m2m_fields=[types])

    @override
    def __str__(self):
        return f"{self.item_ptr} [{self.__class__.__name__}]"

    @cached_property
    def only_used_by(self) -> set[MinionType]:
        return {
            minion_type
            for item_type in self.types.all()
            for minion_type in item_type.only_used_by.all()
        }

    @cached_property
    def shared_by_all_minions(self) -> bool:
        return all(item_type.shared_by_all_minions for item_type in self.types.all())

    @cached_property
    def max_simultaneously_present(self) -> int:
        return min(item_type.max_simultaneously_present for item_type in self.types.all())

    @cached_property
    def requires_presence(self) -> bool:
        return any(item_type.requires_presence for item_type in self.types.all())

    def get_absolute_url(self):
        return url_to_admin_change_form(self)


class MinionItemConversion(ItemConversionBase):
    """
    Practically the same as :class:`item.models.Recipe`, but represents a conversion a minion does (through a
    :class:`MinionItem` of a specific :class:`MinionItemType`) of one or more items to another item.

    E.g. converting iron ores to iron ingots for a "Smelter" ``MinionItemType``,
    or converting *nothing* to diamonds (i.e. generating diamonds) for a "Diamond Spreading" ``MinionItemType``.
    """
    input_items = ItemConversionBase.get_input_items_field(
        through='MinionItemConversionInput',
        related_name='minion_item_conversions_this_is_an_input_for',
        help_text="Only one item is normally selected. If none are selected, a minion will produce the output item(s)"
                  " without needing any input items to convert - which is e.g. the case for the Diamond Spreading.",
    )
    num_output_items = ItemConversionBase.get_num_output_items_field(
        field=models.FloatField,
    )
    output_item = ItemConversionBase.get_output_item_field(
        related_name='minion_item_conversions_this_is_an_output_for',
    )
    for_minion_item_type = models.ForeignKey(
        to=MinionItemType,
        on_delete=models.CASCADE,
        related_name='item_conversions',
        verbose_name="for minion item type",
    )

    # TODO:
    # history = HistoricalRecords(m2m_fields=[input_items])


class MinionItemConversionInput(ItemConversionThroughBase):
    num_items = ItemConversionThroughBase.get_num_items_field(
        field=models.PositiveIntegerField,
    )
    item = ItemConversionThroughBase.get_item_field(
        related_name='minion_item_conversions_this_is_an_input_for_through',
    )
    item_conversion = models.ForeignKey(
        to=MinionItemConversion,
        on_delete=models.CASCADE,
        related_name='input_items_through',
        verbose_name="minion item conversion",
    )

    history = HistoricalRecords()

    class Meta:
        constraints = (
            models.UniqueConstraint(fields=('item', 'item_conversion'),
                                    name="%(class)s_unique_item_per_item_conversion"),
        )

    @override
    def __str__(self):
        return f"{self.num_items_string} for the item conversion {self.item_conversion}"

    def get_absolute_url(self):
        return url_to_admin_change_form(self.item_conversion)


class MinionItemComponent(models.Model):
    """Abstract base class for models representing specific attributes of a :class:`MinionItem`."""
    item_ptr: MinionItem

    class Meta:
        abstract = True

    @override
    def __str__(self):
        return f"{self.item_ptr.item_ptr} [{self.__class__.__name__}]"

    def get_absolute_url(self):
        return url_to_admin_change_form(self)

    @staticmethod
    def get_item_ptr_field(*, related_name: str) -> models.OneToOneField:
        return models.OneToOneField(
            primary_key=True,
            to=MinionItem,
            on_delete=models.CASCADE,
            related_name=related_name,
            verbose_name="minion item pointer",
        )


class MinionSpeedBoosterComponent(MinionItemComponent):
    item_ptr = MinionItemComponent.get_item_ptr_field(
        related_name='speed_booster',
    )
    boost_percentage = models.FloatField(
        validators=[MinValueValidator(0)],
        verbose_name="boost",
        help_text="The unit is percentage. E.g. a value of 0 would mean no boosting at all,"
                  " and a value of 100 would mean a doubling.",
    )

    history = HistoricalRecords()

    @property
    def boost_percentage_multiplier(self) -> float:
        return self.boost_percentage / 100

    @property
    def boost_percentage_display(self) -> str:
        boost_str = f"{standard_format_number(self.boost_percentage)}%"
        if self.boost_percentage >= 100:
            boost_multiplier = (self.boost_percentage + 100) / 100
            boost_str = f"{boost_str} (×{standard_format_number(boost_multiplier)})"
        return boost_str


class MinionConsumableComponent(MinionItemComponent):
    item_ptr = MinionItemComponent.get_item_ptr_field(
        related_name='consumable',
    )
    duration_seconds = models.FloatField(
        validators=[MinValueValidator(1)],
        verbose_name="duration",
        help_text=f"The unit is seconds.",
    )

    history = HistoricalRecords()

    @property
    def duration_display(self) -> str:
        return verbosify_duration(timedelta(seconds=self.duration_seconds))

    @property
    def num_used_per_day(self) -> float:
        return 24 * 60 * 60 / self.duration_seconds


class MinionFuelComponent(MinionItemComponent):
    item_ptr = MinionItemComponent.get_item_ptr_field(
        related_name='minion_fuel',
    )
    speed_booster = models.OneToOneField(
        to=MinionSpeedBoosterComponent,
        on_delete=models.CASCADE,
        related_name='minion_fuel',
        verbose_name="speed booster component",
    )
    consumable = models.OneToOneField(
        to=MinionConsumableComponent,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='minion_fuel',
        verbose_name="consumable component",
        help_text="If not provided, it means that the fuel never runs out.",
    )

    history = HistoricalRecords()

    @property
    def boost_percentage(self) -> float:
        return self.speed_booster.boost_percentage

    @property
    def boost_percentage_multiplier(self) -> float:
        return self.speed_booster.boost_percentage_multiplier

    @property
    def boost_percentage_display(self) -> str:
        return self.speed_booster.boost_percentage_display

    @property
    def is_duration_infinite(self) -> bool:
        return self.consumable is None

    @property
    def duration_seconds(self) -> float:
        if self.is_duration_infinite:
            return float('inf')
        return self.consumable.duration_seconds

    @property
    def duration_display(self) -> str:
        if self.is_duration_infinite:
            return "∞"
        return self.consumable.duration_display

    @property
    def num_used_per_day(self) -> float:
        if self.is_duration_infinite:
            return 0
        return self.consumable.num_used_per_day


class AutomatedShippingComponent(MinionItemComponent):
    item_ptr = MinionItemComponent.get_item_ptr_field(
        related_name='automated_shipping',
    )
    npc_sell_price_percentage = models.FloatField(
        validators=[MinValueValidator(0)],
        verbose_name="NPC sell price percentage",
        help_text="The percentage of the NPC sell price that each generated item (when the storage is full) is"
                  " automatically sold for. E.g. a value of 100 would mean that they're sold for the same value,"
                  " and a value of 0 would effectively mean that the items are destroyed.",
    )

    history = HistoricalRecords()

    @property
    def npc_sell_price_multiplier(self) -> float:
        return self.npc_sell_price_percentage / 100

    @property
    def npc_sell_price_percentage_display(self) -> str:
        return f"{standard_format_number(self.npc_sell_price_percentage)}%"


class MinionUpgradeComponent(MinionItemComponent):
    item_ptr = MinionItemComponent.get_item_ptr_field(
        related_name='minion_upgrade',
    )

    history = HistoricalRecords()


class MinionStorageComponent(MinionItemComponent):
    item_ptr = MinionItemComponent.get_item_ptr_field(
        related_name='storage',
    )
    slots = models.PositiveIntegerField(verbose_name="storage slots")

    history = HistoricalRecords()
