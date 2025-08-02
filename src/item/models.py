import re
from collections.abc import Sequence
from datetime import timedelta
from functools import cache, cached_property
from typing import Final, Self, TypeVar, override

from bs4 import BeautifulSoup
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Count, JSONField, Q, Value
from django.urls import reverse
from django.utils.safestring import SafeString, mark_safe
from simple_history.models import HistoricalRecords

from util.admin_utils import url_to_admin_change_form
from util.datetime_utils import verbosify_duration
from util.misc_utils import format_num_str
from util.model_utils import CachedModelInstanceDescriptor
from util.validators import hex_color_validator


class ItemTier(models.Model):
    DEFAULT_TIER_NAME: Final = 'COMMON'

    name = models.CharField(primary_key=True, max_length=100, verbose_name="name",
                            help_text="One of the possible values of the 'tier' field from Hypixel's items API.")
    value = models.IntegerField(default=-1, verbose_name="value",
                                help_text="Item tiers are naturally sorted by this value.")
    color_code = models.CharField(max_length=6, validators=[hex_color_validator], verbose_name="color hex code")

    @override
    def __str__(self):
        return self.name

    @property
    def color_code_display(self) -> str:
        return f"#{self.color_code}"

    def get_absolute_url(self):
        return url_to_admin_change_form(self)

    @classmethod
    @cache
    def get_default(cls) -> Self:
        tier, _created = cls.objects.get_or_create(name=cls.DEFAULT_TIER_NAME)
        return tier

    @classmethod
    def get_default_pk(cls) -> str:
        return cls.get_default().pk


class ItemCategory(models.Model):
    name = models.CharField(primary_key=True, max_length=100, verbose_name="name",
                            help_text="One of the possible values of the 'category' field from Hypixel's items API.")

    class Meta:
        verbose_name = "item category"
        verbose_name_plural = "item categories"

    @override
    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return url_to_admin_change_form(self)


class MaterialQueryset(models.QuerySet):

    def has_color_code(self) -> Self:
        return self.exclude(color_code="")

    def has_no_color_code(self) -> Self:
        return self.filter(color_code="")

    def has_skull_skin(self) -> Self:
        return self.filter(skull_skin__isnull=False)

    def has_non_skull_skin(self) -> Self:
        return self.filter(skull_skin__isnull=True)


class Material(models.Model):
    base_material_id = models.CharField(max_length=100, verbose_name="base material ID",
                                        help_text="One of the possible values of the 'material' field from"
                                                  " Hypixel's items API.")
    glowing = models.BooleanField(blank=True, default=False)
    color_code = models.CharField(blank=True, max_length=6, verbose_name="color hex code",
                                  help_text="Usually the dye color of a piece of leather armor.")
    skull_skin = models.JSONField(blank=True, null=True, verbose_name="skull skin",
                                  help_text="A JSON object with the keys 'value' (the Base64 value of a skull skin)"
                                            " and 'signature' (not used in this project)."
                                            " ('base_material_id' must have the value 'SKULL_ITEM' to set this field.)")

    objects = MaterialQueryset.as_manager()
    history = HistoricalRecords()

    @override
    def __str__(self):
        string = self.base_material_id
        if self.glowing:
            string += "; glowing"
        if self.color_code:
            string += f"; color {self.color_code_display}"
        if self.skull_skin:
            string += "; has skull skin"
        return string

    @property
    def color_code_display(self) -> str:
        return f"#{self.color_code}"

    @cached_property
    def image_url(self) -> SafeString | None:
        # Avoids circular importing
        from util.material_utils import skull_skin_dict_from_material, skull_skin_url_from_dict

        skull_skin_dict = skull_skin_dict_from_material(self)
        if not skull_skin_dict:
            return None

        url = skull_skin_url_from_dict(skull_skin_dict)
        return mark_safe(url)

    def get_absolute_url(self):
        return url_to_admin_change_form(self)


class ItemQuerySet(models.QuerySet):
    NO_EXTRA_DATA_QUERY: Final = Q(extra_data={}) | Q(extra_data=Value(None, JSONField()))

    def npc_sellable(self) -> Self:
        return self.filter(npc_sell_price__isnull=False)

    def has_extra_data(self) -> Self:
        return self.exclude(self.NO_EXTRA_DATA_QUERY)

    def has_no_extra_data(self) -> Self:
        return self.filter(self.NO_EXTRA_DATA_QUERY)

    def select_related_objects(self) -> Self:
        return self.select_related(
            'tier', 'category', 'material',
            'minion', 'minion_item',
        )


class Item(models.Model):
    FORMATTING_CODE_REGEX_PARAM: Final = 'code_char'
    FORMATTING_CODE_REGEX: Final = re.compile(fr"§(?P<{FORMATTING_CODE_REGEX_PARAM}>[0-9a-z])")
    VERBOSE_COLOR_NAME_REGEX_PARAM: Final = 'name'
    VERBOSE_COLOR_NAME_REGEX: Final = re.compile(fr"%%(?P<{VERBOSE_COLOR_NAME_REGEX_PARAM}>\w+)%%")
    TEXT_FORMATTING_REGEX: Final = re.compile(fr"{FORMATTING_CODE_REGEX.pattern}|{VERBOSE_COLOR_NAME_REGEX.pattern}")

    id = models.CharField(primary_key=True, max_length=64, verbose_name="ID",
                          help_text="The 'id' field from Hypixel's API.")
    name = models.CharField(max_length=100, verbose_name="name",
                            help_text="The 'name' field from Hypixel's API.")
    tier = models.ForeignKey(
        to=ItemTier,
        on_delete=models.PROTECT,
        default=ItemTier.get_default_pk,
        related_name='items',
        verbose_name="tier",
    )
    category = models.ForeignKey(
        to=ItemCategory,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='items',
        verbose_name="category",
    )
    material = models.ForeignKey(
        to=Material,
        on_delete=models.PROTECT,
        related_name='items',
        verbose_name="material",
    )
    npc_sell_price = models.FloatField(null=True, blank=True, validators=[MinValueValidator(0)],
                                       verbose_name="NPC sell price")
    extra_data = models.JSONField(blank=True, verbose_name="extra JSON data",
                                  help_text="The remaining fields from Hypixel's API.")

    objects = ItemQuerySet.as_manager()
    history = HistoricalRecords(related_name='log')

    COMPOST: Final[Self] = CachedModelInstanceDescriptor(pk='COMPOST')
    BIOFUEL: Final[Self] = CachedModelInstanceDescriptor(pk='BIOFUEL')
    OIL_BARREL: Final[Self] = CachedModelInstanceDescriptor(pk='OIL_BARREL')
    VOLTA: Final[Self] = CachedModelInstanceDescriptor(pk='VOLTA')

    @override
    def __str__(self):
        return self.clean_name

    def __html__(self) -> SafeString:
        from item.templatetags.item_tags import item_text  # Avoids circular importing

        return item_text(self)

    @property
    def clean_name(self) -> str:
        from item.templatetags.item_tags import html_from_minecraft_formatting  # Avoids circular importing

        # Remove any formatting codes from the name
        name_html = html_from_minecraft_formatting(self.name)
        return BeautifulSoup(name_html, 'html.parser').text

    def get_absolute_url(self):
        return reverse('item_detail', args=[self.pk])

    def get_num_string(self, num: int | float) -> str:
        return f"{format_num_str(num)} {self}"


class ItemConversionBaseQuerySet(models.QuerySet):

    def get_from_inputs_and_output(self, *,
                                   input_items: Sequence[Item] | models.QuerySet[Item],
                                   output_item: Item) -> 'ItemConversionBase':
        """
        :return: The :class:`ItemConversionBase` object having the *exact* set of ``input_items`` and ``output_item``
                 as provided. *(This assumes that exactly one object has the mentioned combination of values,
                 or an exception will be raised.)*
        :raise DoesNotExist:
        :raise MultipleObjectsReturned:
        """
        qs = (
            self.filter(output_item=output_item)
            .annotate(input_items_count=Count('input_items'))
            # Filter away (exclude) the objects that might have the same `input_items` *in addition to* some extra ones
            .filter(input_items_count=len(input_items))
        )
        # Filter the objects that have all of the `input_items`
        for input_item in input_items:
            qs = qs.filter(input_items=input_item)
        # Remove duplicates that can appear when filtering on values across tables
        qs = qs.distinct()
        return qs.get()


class ItemConversionBase(models.Model):
    NumOutputItemsT = TypeVar('NumOutputItemsT', bound=models.PositiveIntegerField | models.FloatField)

    input_items: models.QuerySet[Item]
    num_output_items: int | float
    output_item: Item

    objects = ItemConversionBaseQuerySet.as_manager()

    class Meta:
        abstract = True

    @override
    def __str__(self):
        item_through: ItemConversionThroughBase
        input_item_num_strings = (item_through.num_items_string for item_through in self._input_items_through.all())
        input_items_str = " + ".join(input_item_num_strings)
        return f"{input_items_str or "∅"} → {self.output_item.get_num_string(self.num_output_items)}"

    @cached_property
    def _input_items_through(self) -> models.QuerySet['ItemConversionThroughBase']:
        return getattr(self, self._get_input_items__through__related_name())

    def get_absolute_url(self):
        return url_to_admin_change_form(self)

    @classmethod
    def _get_input_items__through__related_name(cls) -> str:
        # `m2m_field_name()` is part of Django's internal API
        through_model_foreign_key_name = cls._meta.get_field('input_items').m2m_field_name()
        through_model = cls._get_input_items__through_model()
        through_model_foreign_key_rel = getattr(through_model, through_model_foreign_key_name).field
        return through_model_foreign_key_rel.remote_field.related_name

    @classmethod
    def _get_input_items__through_model(cls) -> type['ItemConversionThroughBase']:
        # noinspection PyUnresolvedReferences
        return cls.input_items.through

    @staticmethod
    def get_input_items_field(*, through: str | type['ItemConversionThroughBase'], related_name: str,
                              help_text: str = None) -> models.ManyToManyField:
        return models.ManyToManyField(
            to=Item,
            through=through,
            related_name=related_name,
            verbose_name="input items",
            help_text=help_text,
        )

    @staticmethod
    def get_num_output_items_field(*, field: type(NumOutputItemsT)) -> NumOutputItemsT:
        return field(
            default=1,
            validators=[MinValueValidator(2 ** -32), MaxValueValidator(64)],
            verbose_name="number of output items",
        )

    @staticmethod
    def get_output_item_field(*, related_name: str, help_text: str = None) -> models.ForeignKey:
        return models.ForeignKey(
            to=Item,
            on_delete=models.CASCADE,
            related_name=related_name,
            verbose_name="output item",
            help_text=help_text,
        )


class Recipe(ItemConversionBase):
    class CompactingChoice(models.TextChoices):
        NO = 'no', "No"
        NORMAL = 'nor', "Normal"
        SUPER = 'sup', "Super"

    input_items = ItemConversionBase.get_input_items_field(
        through='RecipeItem',
        related_name='recipes_this_is_an_input_for',
    )
    num_output_items = ItemConversionBase.get_num_output_items_field(
        field=models.PositiveIntegerField,
    )
    output_item = ItemConversionBase.get_output_item_field(
        related_name='recipes_this_is_an_output_for',
    )
    compacting = models.CharField(
        blank=True,
        max_length=3,
        choices=CompactingChoice,
        default=CompactingChoice.NO,
        verbose_name="compacting",
        help_text=f"Whether the recipe is a compacting recipe for the input item(s), such that e.g. a Compactor"
                  f" (if '{CompactingChoice.NORMAL.label}' is selected) or a Super Compactor 3000"
                  f" (if '{CompactingChoice.SUPER.label}' is selected) would automatically compact the input item(s)"
                  f" into the output item.",
    )

    # TODO:
    # history = HistoricalRecords(m2m_fields=[input_items])


class ForgeRecipe(ItemConversionBase):
    input_items = ItemConversionBase.get_input_items_field(
        through='item.ForgeRecipeItem',
        related_name='forge_recipes_this_is_an_input_for',
    )
    num_output_items: Final = 1
    output_item = ItemConversionBase.get_output_item_field(
        related_name='forge_recipes_this_is_an_output_for',
    )
    duration_seconds = models.PositiveIntegerField(verbose_name="duration (seconds)")

    # TODO:
    # history = HistoricalRecords(m2m_fields=[input_items])

    @property
    def duration(self) -> timedelta:
        return timedelta(seconds=self.duration_seconds)

    @property
    def verbose_duration(self) -> str:
        return verbosify_duration(self.duration)


class ItemConversionThroughBase(models.Model):
    NumItemsT = TypeVar('NumItemsT', bound=models.PositiveIntegerField | models.FloatField)

    num_items: int | float
    item: Item

    class Meta:
        abstract = True

    @override
    def __str__(self):
        return self.num_items_string

    @property
    def num_items_string(self) -> str:
        return self.item.get_num_string(self.num_items)

    @staticmethod
    def get_num_items_field(*, field: type(NumItemsT)) -> NumItemsT:
        return field(
            default=1,
            validators=[MinValueValidator(1), MaxValueValidator(9 * 64)],
            verbose_name="number of items",
        )

    @staticmethod
    def get_item_field(*, related_name: str, help_text: str = None) -> models.ForeignKey:
        return models.ForeignKey(
            to=Item,
            on_delete=models.CASCADE,
            related_name=related_name,
            verbose_name="item",
            help_text=help_text,
        )


class RecipeItem(ItemConversionThroughBase):
    num_items = ItemConversionThroughBase.get_num_items_field(
        field=models.PositiveIntegerField,
    )
    item = ItemConversionThroughBase.get_item_field(
        related_name='recipes_this_is_an_input_for_through',
    )
    recipe = models.ForeignKey(
        to=Recipe,
        on_delete=models.CASCADE,
        related_name='input_items_through',
        verbose_name="recipe",
    )

    history = HistoricalRecords()

    class Meta:
        constraints = (
            models.UniqueConstraint(fields=('item', 'recipe'), name="%(class)s_unique_item_per_recipe"),
        )

    @override
    def __str__(self):
        return f"{self.num_items_string} for the recipe {self.recipe}"

    def get_absolute_url(self):
        return url_to_admin_change_form(self.recipe)


class ForgeRecipeItem(ItemConversionThroughBase):
    num_items = ItemConversionThroughBase.get_num_items_field(
        field=models.PositiveIntegerField,
    )
    item = ItemConversionThroughBase.get_item_field(
        related_name='forge_recipes_this_is_an_input_for_through',
    )
    recipe = models.ForeignKey(
        to=ForgeRecipe,
        on_delete=models.CASCADE,
        related_name='input_items_through',
        verbose_name="forge recipe",
    )

    history = HistoricalRecords()

    class Meta:
        constraints = (
            models.UniqueConstraint(fields=('item', 'recipe'), name="%(class)s_unique_item_per_recipe"),
        )

    @override
    def __str__(self):
        return f"{self.num_items_string} for the forge recipe {self.recipe}"

    def get_absolute_url(self):
        return url_to_admin_change_form(self.recipe)


class CompostableComponent(models.Model):
    ORGANIC_MATTER_PER_COMPOST: Final = 4000
    MACHINE_FUEL_PER_COMPOST: Final = 2000

    item_ptr = models.OneToOneField(
        primary_key=True,
        to=Item,
        on_delete=models.CASCADE,
        related_name='compostable',
        verbose_name="item pointer",
    )
    organic_matter_quantity = models.FloatField(
        validators=[MinValueValidator(0)],
        verbose_name="organic matter quantity",
    )

    history = HistoricalRecords()

    @override
    def __str__(self):
        return f"{self.item_ptr} [{self.__class__.__name__}]"

    def get_absolute_url(self):
        return url_to_admin_change_form(self)
