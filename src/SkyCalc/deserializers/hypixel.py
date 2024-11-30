import dataclasses
from abc import ABC
from copy import deepcopy
from dataclasses import dataclass
from typing import override

from django.db.models import Model

from item.models import Item, ItemCategory, ItemTier, Material
from minion.models import Minion, MinionType
from util.material_utils import convert_rgb_to_hex
from util.model_utils import update_if_different
from .caching import LazyCacheStruct, MaterialStruct


@dataclass(kw_only=True)
class ChangedObjectsStruct:
    created: list[Model] = dataclasses.field(default_factory=list)
    updated: list[Model] = dataclasses.field(default_factory=list)
    deleted: list[Model] = dataclasses.field(default_factory=list)


def deserialize_and_update_items(json_response: dict, *, model_caches: LazyCacheStruct) -> ChangedObjectsStruct:
    """
    Deserializes the response from `Hypixel's items API <https://api.hypixel.net/resources/skyblock/items>`_
    by creating/updating model objects based on the contents.
    """
    changed_objs_struct = ChangedObjectsStruct()

    for item_dict in json_response['items']:
        item_deserializer = ItemDeserializer(item_dict, model_caches=model_caches)
        item = item_deserializer.create_or_update_item()
        changed_objs_struct.created.extend(item_deserializer.created)
        changed_objs_struct.updated.extend(item_deserializer.updated)

        minion_deserializer = MinionDeserializer(item, model_caches=model_caches)
        minion_deserializer.create_or_update_minion_items()
        changed_objs_struct.created.extend(minion_deserializer.created)
        changed_objs_struct.updated.extend(minion_deserializer.updated)

    return changed_objs_struct


class ModelDeserializer(ABC):

    def __init__(self, *, model_caches: LazyCacheStruct):
        self.model_caches = model_caches
        self.created: list[Model] = []
        self.updated: list[Model] = []
        self.deleted: list[Model] = []


class ItemDeserializer(ModelDeserializer):

    @override
    def __init__(self, item_dict: dict, *, model_caches: LazyCacheStruct):
        super().__init__(model_caches=model_caches)
        item_dict = deepcopy(item_dict)

        self.pk = item_dict.pop('id')
        self.name = item_dict.pop('name')
        self.tier_data = {
            'tier': item_dict.pop('tier', None),
        }
        self.category_data = {
            'category': item_dict.pop('category', None),
        }
        self.material_data = {
            'material': item_dict.pop('material', None),
            'glowing': item_dict.pop('glowing', None),
            'color': item_dict.pop('color', None),
            'skin': item_dict.pop('skin', None),
        }
        self.npc_sell_price = item_dict.pop('npc_sell_price', None)
        self.extra_data = item_dict

    @property
    def tier(self) -> ItemTier:
        tier = self.tier_data['tier']
        if not tier:
            # This method is cached
            return ItemTier.get_default()

        item_tier = self.model_caches.tier.get(name=tier)
        if not item_tier:
            item_tier = ItemTier.objects.create(name=tier)
            self.model_caches.tier.update(item_tier)
            self.created.append(item_tier)
        return item_tier

    @property
    def category(self) -> ItemCategory | None:
        category = self.category_data['category']
        if not category:
            return None

        item_category = self.model_caches.category.get(name=category)
        if not item_category:
            item_category = ItemCategory.objects.create(name=category)
            self.model_caches.category.update(item_category)
            self.created.append(item_category)
        return item_category

    @property
    def material(self) -> Material | None:
        material = self.material_data['material']
        if not material:
            return None

        color = self.material_data['color']
        color_code = convert_rgb_to_hex(color) if color else ""

        material_struct = MaterialStruct(
            base_material_id=material,
            glowing=self.material_data['glowing'] or False,
            color_code=color_code,
            skull_skin=self.material_data['skin'],
        )
        item_material = self.model_caches.material.get(material_struct=material_struct)
        if not item_material:
            item_material = Material.objects.create(
                base_material_id=material_struct.base_material_id,
                glowing=material_struct.glowing,
                color_code=material_struct.color_code,
                skull_skin=dataclasses.asdict(material_struct.skull_skin) if material_struct.skull_skin else None,
            )
            self.model_caches.material.update(item_material)
            self.created.append(item_material)
        return item_material

    def create_or_update_item(self) -> Item:
        field_names = (field.name for field in Item._meta.fields if not field.primary_key)
        item = self.model_caches.item.get(pk=self.pk)
        if item:
            created = changed = False
        else:
            item = Item(pk=self.pk)
            # A created item will necessarily be changed
            created = changed = True

        new_fields = {field_name: getattr(self, field_name) for field_name in field_names}
        if update_if_different(item, **new_fields):
            changed = True

        if changed:
            item.save()
            # A created item has necessarily been changed
            if created:
                self.model_caches.item.update(item)
                self.created.append(item)
            else:
                self.updated.append(item)
        return item


class MinionDeserializer(ModelDeserializer):

    @override
    def __init__(self, deserialized_item: Item, *, model_caches: LazyCacheStruct):
        super().__init__(model_caches=model_caches)

        self.item = deserialized_item
        self.extra_data: dict = deserialized_item.extra_data

    def create_or_update_minion_items(self) -> None:
        self._create_or_update_minion()

    def _create_or_update_minion(self) -> Minion | None:
        minion_type = self._create_or_update_minion_type()
        if not minion_type:
            return None
        generator_tier = self.extra_data['generator_tier']

        minion = self.model_caches.minion.get(type=minion_type, tier=generator_tier)
        if minion:
            if update_if_different(minion, type=minion_type, tier=generator_tier):
                self.updated.append(minion)
        else:
            minion = Minion.objects.create(
                item_ptr=self.item,
                type=minion_type,
                tier=generator_tier,
            )
            self.model_caches.minion.update(minion)
            self.created.append(minion)
        return minion

    def _create_or_update_minion_type(self) -> MinionType | None:
        generator = self.extra_data.get('generator')
        if not generator:
            return None
        name = MinionType.get_name_from_item_name(self.item.name)

        minion_type = self.model_caches.minion_type.get(pk=generator)
        if minion_type:
            if update_if_different(minion_type, name=name):
                self.updated.append(minion_type)
        else:
            minion_type = MinionType.objects.create(
                pk=generator,
                name=name,
            )
            self.model_caches.minion_type.update(minion_type)
            self.created.append(minion_type)
        return minion_type
