from abc import abstractmethod
from functools import cache

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import JSONField, Q, Value

from util.validators import hex_color_validator


class ItemTier(models.Model):
    DEFAULT_TIER_NAME = 'COMMON'

    name = models.CharField(primary_key=True, max_length=100, verbose_name="name",
                            help_text="One of the possible values of the 'tier' field from Hypixel's items API.")
    value = models.IntegerField(default=-1, verbose_name="value",
                                help_text="Item tiers are naturally sorted by this value.")
    color_code = models.CharField(max_length=6, validators=[hex_color_validator], verbose_name="color hex code")

    def __str__(self):
        return self.name

    @property
    def color_code_display(self):
        return f"#{self.color_code}"

    @classmethod
    @cache
    def get_default(cls) -> 'ItemTier':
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

    def __str__(self):
        return self.name


class MaterialQueryset(models.QuerySet):

    def has_color_code(self):
        return self.exclude(color_code="")

    def has_no_color_code(self):
        return self.filter(color_code="")

    def has_skull_skin(self):
        return self.exclude(skull_skin="")

    def has_non_skull_skin(self):
        return self.filter(skull_skin="")


class Material(models.Model):
    base_material_id = models.CharField(max_length=100, verbose_name="base material ID",
                                        help_text="One of the possible values of the 'material' field from"
                                                  " Hypixel's items API.")
    glowing = models.BooleanField(blank=True, default=False)
    color_code = models.CharField(blank=True, max_length=6, verbose_name="color hex code",
                                  help_text="Usually the dye color of a piece of leather armor.")
    skull_skin = models.TextField(blank=True, verbose_name="skull skin",
                                  help_text="The Base64 value of a skull skin"
                                            " (requires 'base_material_id' to have the value 'SKULL_ITEM').")

    objects = MaterialQueryset.as_manager()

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
    def color_code_display(self):
        return f"#{self.color_code}"


class ItemQuerySet(models.QuerySet):
    NO_EXTRA_DATA_QUERY = Q(extra_data={}) | Q(extra_data=Value(None, JSONField()))

    def npc_sellable(self):
        return self.filter(npc_sell_price__isnull=False)

    def has_extra_data(self):
        return self.exclude(self.NO_EXTRA_DATA_QUERY)

    def has_no_extra_data(self):
        return self.filter(self.NO_EXTRA_DATA_QUERY)

    def select_related_objects(self):
        return self.select_related(
            'tier', 'category', 'material',
            'minion', 'minion_item',
        )


class Item(models.Model):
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

    def __str__(self):
        return self.name

    def get_num_string(self, num: int):
        return f"{num}x {self}"


class ItemConversionBase(models.Model):
    input_items: models.QuerySet[Item]
    num_output_items = models.IntegerField(default=1, validators=[MinValueValidator(1), MaxValueValidator(64)],
                                           verbose_name="number of output items")
    output_item: Item

    class Meta:
        abstract = True

    def __str__(self):
        item_through: ItemConversionThroughBase
        input_item_num_strings = (item_through.num_items_string for item_through in self.input_items__through.all())
        return f"{' + '.join(input_item_num_strings)} → {self.output_item.get_num_string(self.num_output_items)}"

    @property
    @abstractmethod
    def input_items__through(self) -> models.QuerySet['ItemConversionThroughBase']: ...

    @staticmethod
    def get_input_items_field(*, through: str | type['ItemConversionThroughBase'], related_name: str,
                              help_text: str = None):
        return models.ManyToManyField(
            to=Item,
            through=through,
            related_name=related_name,
            verbose_name="input items",
            help_text=help_text,
        )

    @staticmethod
    def get_output_item_field(*, related_name: str, help_text: str = None):
        return models.ForeignKey(
            to=Item,
            on_delete=models.CASCADE,
            related_name=related_name,
            verbose_name="output item",
            help_text=help_text,
        )


class Recipe(ItemConversionBase):
    input_items = ItemConversionBase.get_input_items_field(
        through='RecipeItem',
        related_name='recipes_this_is_an_input_for',
    )
    output_item = ItemConversionBase.get_output_item_field(
        related_name='recipes_this_is_an_output_for',
    )
    compacting = models.BooleanField(
        blank=True,
        default=False,
        verbose_name="compacting",
        help_text="Whether the recipe is a compacting recipe for the input item(s), such that a Compactor"
                  " (or any of its variants) would automatically compact the input item(s) into the output item.")

    @property
    def input_items__through(self) -> models.QuerySet['RecipeItem']:
        return self.input_recipe_items


class ItemConversionThroughBase(models.Model):
    item: Item
    num_items = models.IntegerField(default=1, validators=[MinValueValidator(1), MaxValueValidator(9 * 64)],
                                    verbose_name="number of items")

    class Meta:
        abstract = True

    def __str__(self):
        return self.num_items_string

    @property
    def num_items_string(self):
        return self.item.get_num_string(self.num_items)

    @staticmethod
    def get_item_field(*, related_name: str, help_text: str = None):
        return models.ForeignKey(
            to=Item,
            on_delete=models.CASCADE,
            related_name=related_name,
            verbose_name="item",
            help_text=help_text,
        )


class RecipeItem(ItemConversionThroughBase):
    item = ItemConversionThroughBase.get_item_field(
        related_name='recipe_items',
    )
    recipe = models.ForeignKey(
        to=Recipe,
        on_delete=models.CASCADE,
        related_name='input_recipe_items',
        verbose_name="recipe",
    )

    class Meta:
        constraints = (
            models.UniqueConstraint(fields=('item', 'recipe'), name="%(class)s_unique_item_per_recipe"),
        )

    def __str__(self):
        return f"{self.num_items_string} for the recipe {self.recipe}"
