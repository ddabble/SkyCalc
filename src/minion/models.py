import re
from datetime import timedelta

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from roman import toRoman

from item.models import Item, ItemConversionBase, ItemConversionThroughBase
from util.admin_utils import url_to_admin_change_form
from util.datetime_utils import verbosify_duration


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

    def __str__(self):
        return self.name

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

    class Meta:
        constraints = (
            models.UniqueConstraint(fields=('item', 'minion_type'), name="%(class)s_unique_item_per_minion_type"),
        )

    def __str__(self):
        return f"{self.num_items_string} produced by {self.minion_type}"

    def get_absolute_url(self):
        return url_to_admin_change_form(self.minion_type)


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

    class Meta:
        constraints = (
            models.UniqueConstraint(fields=('tier', 'type'), name="%(class)s_unique_tier_per_minion_type"),
        )

    def __str__(self):
        return self.name

    @property
    def name(self):
        return f"{self.type} {toRoman(self.tier)}"

    @property
    def cooldown_display(self):
        return f"{self.cooldown_seconds}s"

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
    max_simultaneously_present = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
        verbose_name="max number simultaneously present",
        help_text="How many items of this type can be simultaneously present for each minion."
                  " E.g. 1 for fuels, pets or beacons, and 2 for minion upgrades.",
    )
    requires_presence = models.BooleanField(
        default=False,
        verbose_name="requires presence",
        help_text="Whether items of this type requires that the player is online and on their island"
                  " for the items to take effect.",
    )

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return url_to_admin_change_form(self)

    # def apply_effects(self, minion, existing_generated_items, ...)


class MinionItem(models.Model):
    """A model for all :class:`Item` objects that affect minions in some way."""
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
                  " select e.g. Smelter *and* Super Compactor.",
    )

    def __str__(self):
        return f"{self.item_ptr} [{self.__class__.__name__}]"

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

    class Meta:
        constraints = (
            models.UniqueConstraint(fields=('item', 'item_conversion'),
                                    name="%(class)s_unique_item_per_item_conversion"),
        )

    def __str__(self):
        return f"{self.num_items_string} for the item conversion {self.item_conversion}"

    def get_absolute_url(self):
        return url_to_admin_change_form(self.item_conversion)


class MinionItemComponent(models.Model):
    """Abstract base class for models representing specific attributes of a :class:`MinionItem`."""
    item_ptr: MinionItem

    class Meta:
        abstract = True

    def __str__(self):
        return f"{self.item_ptr} [{self.__class__.__name__}]"

    def get_absolute_url(self):
        return url_to_admin_change_form(self)

    @staticmethod
    def get_item_ptr_field(*, related_name: str) -> models.OneToOneField:
        return models.OneToOneField(
            primary_key=True,
            to=MinionItem,
            on_delete=models.CASCADE,
            related_name=related_name,
            verbose_name="item pointer",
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


class MinionFuelComponent(MinionItemComponent):
    INFINITE_DURATION = 1234567890

    item_ptr = MinionItemComponent.get_item_ptr_field(
        related_name='minion_fuel',
    )
    speed_booster_id = models.OneToOneField(
        to=MinionSpeedBoosterComponent,
        on_delete=models.CASCADE,
        related_name='minion_fuel',
        verbose_name="speed booster component ID",
    )
    duration_seconds = models.FloatField(
        validators=[MinValueValidator(1), MaxValueValidator(INFINITE_DURATION)],
        verbose_name="duration",
        help_text=f"The unit is seconds. The special value {INFINITE_DURATION} means that the fuel never runs out.",
    )

    @property
    def duration_display(self):
        return verbosify_duration(timedelta(seconds=self.duration_seconds))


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


class MinionUpgradeComponent(MinionItemComponent):
    item_ptr = MinionItemComponent.get_item_ptr_field(
        related_name='minion_upgrade',
    )
