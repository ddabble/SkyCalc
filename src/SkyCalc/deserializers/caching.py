from abc import ABC, abstractmethod
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from functools import cached_property, reduce
from typing import Any, ClassVar, Final, TypeVar, override

from django.db.models import QuerySet

from item.models import (
    Item, ItemCategory, ItemConversionBase, ItemConversionBaseQuerySet, ItemConversionThroughBase, ItemTier, Material,
    Recipe, RecipeItem,
)
from minion.models import (
    Minion, MinionItemConversion, MinionItemConversionInput, MinionItemType, MinionProductionItem, MinionType,
)


ItemConversionBaseT = TypeVar('ItemConversionBaseT', bound=ItemConversionBase)
ItemConversionThroughBaseT = TypeVar('ItemConversionThroughBaseT', bound=ItemConversionThroughBase)

MODEL_STRUCT_ARGS: Final = {'eq': True, 'frozen': True, 'unsafe_hash': True, 'kw_only': True}


@dataclass(**MODEL_STRUCT_ARGS)
class MaterialStruct:
    base_material_id: str
    glowing: bool
    color_code: str
    skull_skin: str

    @staticmethod
    def from_obj(material: Material) -> 'MaterialStruct':
        return MaterialStruct(
            base_material_id=material.base_material_id,
            glowing=material.glowing,
            color_code=material.color_code,
            skull_skin=material.skull_skin,
        )


class ModelCache(ABC):
    queryset: QuerySet

    def __init__(self, *, queryset: QuerySet = None):
        self.queryset = queryset or self.queryset

    @abstractmethod
    def get(self, **kwargs): ...

    @abstractmethod
    def update(self, *args) -> None: ...

    def get_queryset(self) -> QuerySet:
        # Refresh the queryset using `all()`
        return self.queryset.all()


class ItemCache(ModelCache):
    queryset = Item.objects.select_related_objects()

    @override
    def __init__(self, *, queryset: QuerySet = None):
        super().__init__(queryset=queryset)

        item: Item
        self.pk_to_item = {
            item.pk: item for item in self.get_queryset()
        }

    # noinspection PyShadowingBuiltins
    @override
    def get(self, *, pk: str) -> Item | None:
        return self.pk_to_item.get(pk)

    @override
    def update(self, item: Item) -> None:
        self.pk_to_item[item.pk] = item


class ItemNameCache(ItemCache):

    @override
    def __init__(self, *, queryset: QuerySet = None):
        # Skip the constructor of `ItemCache`
        super(ItemCache, self).__init__(queryset=queryset)

        item: Item
        self.lowercase_name_to_item = {
            item.name.lower(): item for item in self.get_queryset()
        }

    @override
    def get(self, *, lowercase_name: str) -> Item | None:
        return self.lowercase_name_to_item.get(lowercase_name)


class ItemTierCache(ModelCache):
    queryset = ItemTier.objects.all()

    @override
    def __init__(self, *, queryset: QuerySet = None):
        super().__init__(queryset=queryset)

        tier: ItemTier
        self.name_to_tier = {
            tier.name: tier for tier in self.get_queryset()
        }

    @override
    def get(self, *, name: str) -> ItemTier | None:
        return self.name_to_tier.get(name)

    @override
    def update(self, item_tier: ItemTier) -> None:
        self.name_to_tier[item_tier.name] = item_tier


class ItemCategoryCache(ModelCache):
    queryset = ItemCategory.objects.all()

    @override
    def __init__(self, *, queryset: QuerySet = None):
        super().__init__(queryset=queryset)

        category: ItemCategory
        self.name_to_category = {
            category.name: category for category in self.get_queryset()
        }

    @override
    def get(self, *, name: str) -> ItemCategory | None:
        return self.name_to_category.get(name)

    @override
    def update(self, item_category: ItemCategory) -> None:
        self.name_to_category[item_category.name] = item_category


class MaterialCache(ModelCache):
    queryset = Material.objects.all()

    @override
    def __init__(self, *, queryset: QuerySet = None):
        super().__init__(queryset=queryset)

        material: Material
        self.struct_to_material = {
            MaterialStruct.from_obj(material): material for material in self.get_queryset()
        }

    @override
    def get(self, *, material_struct: MaterialStruct) -> Material | None:
        return self.struct_to_material.get(material_struct)

    @override
    def update(self, material: Material) -> None:
        self.struct_to_material[MaterialStruct.from_obj(material)] = material


class MinionTypeCache(ModelCache):
    queryset = MinionType.objects.all()

    @override
    def __init__(self, *, queryset: QuerySet = None):
        super().__init__(queryset=queryset)

        minion_type: MinionType
        self.pk_to_type = {
            minion_type.pk: minion_type for minion_type in self.get_queryset()
        }

    # noinspection PyShadowingBuiltins
    @override
    def get(self, *, pk: str) -> MinionType | None:
        return self.pk_to_type.get(pk)

    @override
    def update(self, minion_type: MinionType) -> None:
        self.pk_to_type[minion_type.pk] = minion_type


class MinionTypeNameCache(MinionTypeCache):

    @override
    def __init__(self, *, queryset: QuerySet = None):
        # Skip the constructor of `MinionTypeCache`
        super(MinionTypeCache, self).__init__(queryset=queryset)

        minion_type: MinionType
        self.lowercase_name_to_type = {
            minion_type.name.lower(): minion_type for minion_type in self.get_queryset()
        }

    @override
    def get(self, *, lowercase_name: str) -> MinionType | None:
        return self.lowercase_name_to_type.get(lowercase_name)


class MinionProductionItemCache(ModelCache):
    queryset = MinionProductionItem.objects.select_related('item', 'minion_type')

    @override
    def __init__(self, *, queryset: QuerySet = None):
        super().__init__(queryset=queryset)

        mpi: MinionProductionItem
        self.item__and__minion_type__to__production_item = {
            (mpi.item, mpi.minion_type): mpi for mpi in self.get_queryset()
        }

    @override
    def get(self, *, item: Item, minion_type: MinionType) -> MinionProductionItem | None:
        return self.item__and__minion_type__to__production_item.get((item, minion_type))

    @override
    def update(self, production_item: MinionProductionItem) -> None:
        tuple_ = (production_item.item, production_item.minion_type)
        self.item__and__minion_type__to__production_item[tuple_] = production_item


class MinionCache(ModelCache):
    queryset = Minion.objects.select_related('type')

    @override
    def __init__(self, *, queryset: QuerySet = None):
        super().__init__(queryset=queryset)

        minion: Minion
        self.type_and_tier__to__minion = {
            (minion.type, minion.tier): minion for minion in self.get_queryset()
        }

    # noinspection PyShadowingBuiltins
    @override
    def get(self, *, type: MinionType, tier: int) -> Minion | None:
        return self.type_and_tier__to__minion.get((type, tier))

    @override
    def update(self, minion: Minion) -> None:
        tuple_ = (minion.type, minion.tier)
        self.type_and_tier__to__minion[tuple_] = minion


class MinionItemTypeCache(ModelCache):
    queryset = MinionItemType.objects.all()

    @override
    def __init__(self, *, queryset: QuerySet = None):
        super().__init__(queryset=queryset)

        item_type: MinionItemType
        self.name_to_item_type = {
            item_type.name: item_type for item_type in self.get_queryset()
        }

    @override
    def get(self, *, name: str) -> MinionItemType | None:
        return self.name_to_item_type.get(name)

    @override
    def update(self, item_type: MinionItemType) -> None:
        self.name_to_item_type[item_type.name] = item_type


class ItemConversionCache(ModelCache, ABC):
    model: ItemConversionBaseT

    @override
    def __init__(self, *, queryset: QuerySet = None):
        self.queryset = self.model.objects.all()
        super().__init__(queryset=queryset)

        self.inputs_and_output__to__item_conversion = {
            (self._get_input_items(conversion), conversion.output_item): conversion
            for conversion in self.get_queryset()
        }
        self.output_to_item_conversions = defaultdict(list)
        for conversion in self.get_queryset():
            self.output_to_item_conversions[conversion.output_item].append(conversion)

    @cached_property
    def prefetched__input_items_through__name(self):
        # noinspection PyProtectedMember
        return self.model._get_input_items__through__related_name()

    @override
    def get(self, *, input_items: Iterable[Item] = None, output_item: Item
            ) -> ItemConversionBaseT | None | list[ItemConversionBaseT]:
        """
        :return: A model instance (or ``None``) if ``input_items`` is provided;
                 otherwise a list of model instances -- which may be empty.
        """
        if input_items is not None:
            tuple_ = (self._sorted_items(input_items), output_item)
            return self.inputs_and_output__to__item_conversion.get(tuple_)
        else:
            return self.output_to_item_conversions.get(output_item) or []

    @override
    def update(self, item_conversion: ItemConversionBaseT) -> None:
        tuple_ = (self._get_input_items(item_conversion), item_conversion.output_item)
        self.inputs_and_output__to__item_conversion[tuple_] = item_conversion

        item_conversions_with_output = self.output_to_item_conversions[item_conversion.output_item]
        if item_conversion not in item_conversions_with_output:
            item_conversions_with_output.append(item_conversion)

    @override
    def get_queryset(self) -> ItemConversionBaseQuerySet[ItemConversionBaseT]:
        return super().get_queryset().select_related('output_item').prefetch_related(
            'input_items', f"{self.prefetched__input_items_through__name}__item",
        )

    @classmethod
    def _get_input_items(cls, item_conversion: ItemConversionBaseT) -> tuple[Item, ...]:
        input_items = item_conversion.input_items.all()
        return tuple(cls._sorted_items(input_items))

    @staticmethod
    def _sorted_items(items: Iterable[Item]) -> tuple[Item, ...]:
        return tuple(sorted(items, key=lambda item: item.pk))


class RecipeCache(ItemConversionCache):
    model = Recipe


class MinionItemConversionCache(ItemConversionCache):
    model = MinionItemConversion

    @override
    def get_queryset(self) -> ItemConversionBaseQuerySet[MinionItemConversion]:
        return super().get_queryset().select_related('for_minion_item_type')


class ItemConversionThroughCache(ModelCache, ABC):
    model: ItemConversionThroughBaseT
    item_conversion_field_name: ClassVar[str]

    @override
    def __init__(self, *, queryset: QuerySet = None):
        self.queryset = self.model.objects.all()
        super().__init__(queryset=queryset)

        self.item__to__item_conversions_through = defaultdict(list)
        for conversion_through in self.get_queryset():
            self.item__to__item_conversions_through[conversion_through.item].append(conversion_through)

        self.item_conversion__to__item_conversions_through = defaultdict(list)
        for conversion_through in self.get_queryset():
            item_conversion = getattr(conversion_through, self.item_conversion_field_name)
            self.item_conversion__to__item_conversions_through[item_conversion].append(conversion_through)

    @override
    def get(self, *, item: Item = None, item_conversion: ItemConversionBase = None) -> list[ItemConversionThroughBaseT]:
        related_field__to__conversions_through = defaultdict(list)
        if item:
            related_field__to__conversions_through['item'] = self.item__to__item_conversions_through.get(item) or []
        if item_conversion:
            related_field__to__conversions_through['item_conversion'] = (
                    self.item_conversion__to__item_conversions_through.get(item_conversion) or []
            )
        if not related_field__to__conversions_through:
            return []

        conversions_through_sets = (set(conversions_through)
                                    for conversions_through in related_field__to__conversions_through.values())
        common_conversions_through = reduce(lambda a, b: a & b, conversions_through_sets)
        return list(common_conversions_through)

    @override
    def update(self, item_conversion_through: ItemConversionThroughBaseT) -> None:
        self._update(item_conversion_through.item, item_conversion_through, self.item__to__item_conversions_through)
        item_conversion = getattr(item_conversion_through, self.item_conversion_field_name)
        self._update(item_conversion, item_conversion_through, self.item_conversion__to__item_conversions_through)

    @staticmethod
    def _update(dict_key, item_conversion_through: ItemConversionThroughBaseT,
                related_field__to__item_conversions_through: defaultdict[Any, list[ItemConversionThroughBaseT]]):
        conversions_through = related_field__to__item_conversions_through[dict_key]
        if item_conversion_through not in conversions_through:
            conversions_through.append(item_conversion_through)

    @override
    def get_queryset(self) -> QuerySet[ItemConversionThroughBaseT]:
        return super().get_queryset().select_related('item', f'{self.item_conversion_field_name}__output_item')


class RecipeItemCache(ItemConversionThroughCache):
    model = RecipeItem
    item_conversion_field_name = 'recipe'

    @override
    def get(self, *, item: Item = None, recipe: Recipe = None,
            compacting: Recipe.CompactingChoice = None) -> list[RecipeItem]:
        recipe_items = super().get(item=item, item_conversion=recipe)
        if compacting:
            # DEV: Assuming that this will always be a small list
            recipe_items = [recipe_item for recipe_item in recipe_items
                            if recipe_item.recipe.compacting == compacting]
        return recipe_items

    @override
    def update(self, recipe_item: RecipeItem) -> None:
        super().update(recipe_item)


class MinionItemConversionInputCache(ItemConversionThroughCache):
    model = MinionItemConversionInput
    item_conversion_field_name = 'item_conversion'

    @override
    def get(self, *, item: Item = None, item_conversion: MinionItemConversion = None,
            for_minion_item_type: MinionItemType = None) -> list[MinionItemConversionInput]:
        conversion_inputs = super().get(item=item, item_conversion=item_conversion)
        if for_minion_item_type:
            # DEV: Assuming that this will always be a small list
            conversion_inputs = [conversion_input for conversion_input in conversion_inputs
                                 if conversion_input.item_conversion.for_minion_item_type == for_minion_item_type]
        return conversion_inputs

    @override
    def update(self, minion_item_conversion_input: MinionItemConversionInput) -> None:
        super().update(minion_item_conversion_input)

    @override
    def get_queryset(self) -> QuerySet[MinionItemConversionInput]:
        return super().get_queryset().select_related('item_conversion__for_minion_item_type')


class LazyCacheStruct:
    item: ItemCache
    item__name: ItemNameCache
    tier: ItemTierCache
    category: ItemCategoryCache
    material: MaterialCache

    minion_type: MinionTypeCache
    minion_type__name: MinionTypeNameCache
    minion_production_item: MinionProductionItemCache
    minion: MinionCache
    minion_item_type: MinionItemTypeCache

    recipe: RecipeCache
    minion_item_conversion: MinionItemConversionCache

    recipe_item: RecipeItemCache
    minion_item_conversion_input: MinionItemConversionInputCache

    def __getattr__(self, name: str):
        """
        This is called for each non-existent attribute.
        When one of the above cache fields with type annotations is queried for the first time,
        the field will be initialized and set (using `setattr()`), which ensures that this method is not called again
        for that specific field.
        """
        # `__annotations__` should contain only the above cache fields
        cache_type = LazyCacheStruct.__annotations__.get(name)
        if cache_type:
            cache = cache_type()
            setattr(self, name, cache)
            return cache
