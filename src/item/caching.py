from abc import ABC
from dataclasses import dataclass

from minion.models import MinionType
from .models import Item, ItemCategory, ItemTier, Material


class ModelCache(ABC):
    pass


class ItemCache(ModelCache):

    def __init__(self):
        self.id_to_item = {
            item.id: item for item in Item.objects.select_related_objects()
        }

    def get(self, *, id: str) -> Item | None:
        return self.id_to_item.get(id)


class ItemTierCache(ModelCache):

    def __init__(self):
        self.name_to_tier = {
            tier.name: tier for tier in ItemTier.objects.all()
        }

    def get(self, *, name: str) -> ItemTier | None:
        return self.name_to_tier.get(name)


class ItemCategoryCache(ModelCache):

    def __init__(self):
        self.name_to_category = {
            category.name: category for category in ItemCategory.objects.all()
        }

    def get(self, *, name: str) -> ItemCategory | None:
        return self.name_to_category.get(name)


@dataclass(eq=True, frozen=True, unsafe_hash=True, kw_only=True)
class MaterialStruct:
    base_material_id: str
    glowing: bool
    color_code: str
    skull_skin: str


class MaterialCache(ModelCache):

    def __init__(self):
        self.struct_to_material = {
            MaterialStruct(
                base_material_id=material.base_material_id,
                glowing=material.glowing,
                color_code=material.color_code,
                skull_skin=material.skull_skin,
            ): material
            for material in Material.objects.all()
        }

    def get(self, *, material_struct: MaterialStruct) -> Material | None:
        return self.struct_to_material.get(material_struct)


class MinionTypeCache(ModelCache):

    def __init__(self):
        self.id_to_type = {
            minion_type.id: minion_type for minion_type in MinionType.objects.all()
        }

    def get(self, *, id: str) -> MinionType | None:
        return self.id_to_type.get(id)

    def update(self, minion_type: MinionType):
        self.id_to_type[minion_type.id] = minion_type


@dataclass(kw_only=True)
class CacheStruct:
    item: ItemCache
    tier: ItemTierCache
    category: ItemCategoryCache
    material: MaterialCache
    minion_type: MinionTypeCache

    @classmethod
    def with_populated_caches(cls) -> 'CacheStruct':
        return cls(
            item=ItemCache(),
            tier=ItemTierCache(),
            category=ItemCategoryCache(),
            material=MaterialCache(),
            minion_type=MinionTypeCache(),
        )
