from abc import ABC, abstractmethod
from collections.abc import Iterable
from dataclasses import dataclass
from functools import cached_property
from typing import TypeVar

from django.db.models import Prefetch

from item.models import Item, ItemCategory, ItemConversionBase, ItemConversionBaseQuerySet, ItemTier, Material, Recipe
from minion.models import Minion, MinionItemConversion, MinionItemType, MinionProductionItem, MinionType


ItemConversionBaseT = TypeVar('ItemConversionBaseT', bound=ItemConversionBase)

MODEL_STRUCT_ARGS = {'eq': True, 'frozen': True, 'unsafe_hash': True, 'kw_only': True}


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
    @abstractmethod
    def get(self, **kwargs): ...

    @abstractmethod
    def update(self, *args): ...


class ItemCache(ModelCache):

    def __init__(self):
        self.id_to_item = {
            item.id: item for item in Item.objects.select_related_objects()
        }

    # noinspection PyShadowingBuiltins
    def get(self, *, id: str) -> Item | None:
        return self.id_to_item.get(id)

    def update(self, item: Item):
        self.id_to_item[item.id] = item


class ItemNameCache(ItemCache):

    # noinspection PyMissingConstructor
    def __init__(self):
        self.lowercase_name_to_item = {
            item.name.lower(): item for item in Item.objects.select_related_objects()
        }

    def get(self, *, lowercase_name: str) -> Item | None:
        return self.lowercase_name_to_item.get(lowercase_name)


class ItemTierCache(ModelCache):

    def __init__(self):
        self.name_to_tier = {
            tier.name: tier for tier in ItemTier.objects.all()
        }

    def get(self, *, name: str) -> ItemTier | None:
        return self.name_to_tier.get(name)

    def update(self, item_tier: ItemTier):
        self.name_to_tier[item_tier.name] = item_tier


class ItemCategoryCache(ModelCache):

    def __init__(self):
        self.name_to_category = {
            category.name: category for category in ItemCategory.objects.all()
        }

    def get(self, *, name: str) -> ItemCategory | None:
        return self.name_to_category.get(name)

    def update(self, item_category: ItemCategory):
        self.name_to_category[item_category.name] = item_category


class MaterialCache(ModelCache):

    def __init__(self):
        self.struct_to_material = {
            MaterialStruct.from_obj(material): material
            for material in Material.objects.all()
        }

    def get(self, *, material_struct: MaterialStruct) -> Material | None:
        return self.struct_to_material.get(material_struct)

    def update(self, material: Material):
        self.struct_to_material[MaterialStruct.from_obj(material)] = material


class MinionTypeCache(ModelCache):

    def __init__(self):
        self.id_to_type = {
            minion_type.id: minion_type for minion_type in MinionType.objects.all()
        }

    # noinspection PyShadowingBuiltins
    def get(self, *, id: str) -> MinionType | None:
        return self.id_to_type.get(id)

    def update(self, minion_type: MinionType):
        self.id_to_type[minion_type.id] = minion_type


class MinionTypeNameCache(MinionTypeCache):

    # noinspection PyMissingConstructor
    def __init__(self):
        self.lowercase_name_to_type = {
            minion_type.name.lower(): minion_type for minion_type in MinionType.objects.all()
        }

    def get(self, *, lowercase_name: str) -> MinionType | None:
        return self.lowercase_name_to_type.get(lowercase_name)


class MinionProductionItemCache(ModelCache):

    def __init__(self):
        self.item__and__minion_type__to__production_item = {
            (mpi.item, mpi.minion_type): mpi
            for mpi in MinionProductionItem.objects.select_related('item', 'minion_type')
        }

    def get(self, *, item: Item, minion_type: MinionType) -> MinionProductionItem | None:
        return self.item__and__minion_type__to__production_item.get((item, minion_type))

    def update(self, production_item: MinionProductionItem):
        tuple_ = (production_item.item, production_item.minion_type)
        self.item__and__minion_type__to__production_item[tuple_] = production_item


class MinionCache(ModelCache):

    def __init__(self):
        self.type_and_tier__to__minion = {
            (minion.type, minion.tier): minion for minion in Minion.objects.select_related('type')
        }

    # noinspection PyShadowingBuiltins
    def get(self, *, type: MinionType, tier: int) -> Minion | None:
        return self.type_and_tier__to__minion.get((type, tier))

    def update(self, minion: Minion):
        tuple_ = (minion.type, minion.tier)
        self.type_and_tier__to__minion[tuple_] = minion


class MinionItemTypeCache(ModelCache):

    def __init__(self):
        self.name_to_item_type = {
            item_type.name: item_type for item_type in MinionItemType.objects.all()
        }

    def get(self, *, name: str) -> MinionItemType | None:
        return self.name_to_item_type.get(name)

    def update(self, item_type: MinionItemType):
        self.name_to_item_type[item_type.name] = item_type


class ItemConversionCache(ModelCache, ABC):
    model: ItemConversionBaseT

    def __init__(self):
        self.inputs_and_output__to__item_conversion = {
            (self._get_input_items(conversion), conversion.output_item): conversion
            for conversion in self.get_queryset()
        }

    @cached_property
    def prefetched__input_items_through__name(self):
        # noinspection PyProtectedMember
        return self.model._get_input_items__through__related_name()

    def get(self, *, input_items: Iterable[Item], output_item: Item) -> ItemConversionBaseT | None:
        tuple_ = (self._sorted_items(input_items), output_item)
        return self.inputs_and_output__to__item_conversion.get(tuple_)

    def update(self, item_conversion: ItemConversionBaseT):
        tuple_ = (self._get_input_items(item_conversion), item_conversion.output_item)
        self.inputs_and_output__to__item_conversion[tuple_] = item_conversion

    def get_queryset(self) -> ItemConversionBaseQuerySet[ItemConversionBaseT]:
        return self.model.objects.select_related('output_item').prefetch_related(
            Prefetch('input_items', queryset=Item.objects.order_by('id')),
            f"{self.prefetched__input_items_through__name}__item",
        )

    @classmethod
    def _get_input_items(cls, item_conversion: ItemConversionBaseT) -> tuple[Item]:
        input_items = item_conversion.input_items.all()
        return tuple(cls._sorted_items(input_items))

    @staticmethod
    def _sorted_items(items: Iterable[Item]) -> tuple[Item]:
        return tuple(sorted(items, key=lambda item: item.id))


class RecipeCache(ItemConversionCache):
    model = Recipe


class MinionItemConversionCache(ItemConversionCache):
    model = MinionItemConversion

    def get_queryset(self) -> ItemConversionBaseQuerySet[MinionItemConversion]:
        return (
            super().get_queryset()
            .select_related('for_minion_item_type')
        )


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
