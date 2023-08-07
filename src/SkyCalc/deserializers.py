from abc import ABC

from django.db.models import Model

from item.caching import CacheStruct, MaterialStruct
from item.models import Item, ItemCategory, ItemTier, Material
from minion.models import Minion, MinionType
from util.material_utils import convert_rgb_to_hex


def deserialize_and_update_items(decoded_json_response: dict) -> tuple[list[Model], list[Model]]:
    """
    Deserializes the response from `Hypixel's items API <https://api.hypixel.net/resources/skyblock/items>`_
    by creating/updating model objects based on the contents.

    :return: A tuple of the created and updated model objects ``(created, updated)``.
    """
    created: list[Model] = []
    updated: list[Model] = []

    caches = CacheStruct.with_populated_caches()

    for item_dict in decoded_json_response['items']:
        item_deserializer = ItemDeserializer(item_dict, caches=caches)
        item = item_deserializer.create_or_update_item()
        created.extend(item_deserializer.created)
        updated.extend(item_deserializer.updated)

        minion_deserializer = MinionDeserializer(item, caches=caches)
        minion_deserializer.create_or_update_minion_items()
        created.extend(minion_deserializer.created)
        updated.extend(minion_deserializer.updated)

    return created, updated


class ModelDeserializer(ABC):
    def __init__(self, *, caches: CacheStruct):
        self.caches = caches
        self.created: list[Model] = []
        self.updated: list[Model] = []


class ItemDeserializer(ModelDeserializer):

    def __init__(self, item_dict: dict, *, caches: CacheStruct):
        super().__init__(caches=caches)

        self.id = item_dict.pop('id')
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

        item_tier = self.caches.tier.get(name=tier)
        if not item_tier:
            item_tier = ItemTier.objects.create(name=tier)
            self.created.append(item_tier)
        return item_tier

    @property
    def category(self) -> ItemCategory | None:
        category = self.category_data['category']
        if not category:
            return None

        item_category = self.caches.category.get(name=category)
        if not item_category:
            item_category = ItemCategory.objects.create(name=category)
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
            skull_skin=self.material_data['skin'] or "",
        )
        item_material = self.caches.material.get(material_struct=material_struct)
        if not item_material:
            item_material = Material.objects.create(
                base_material_id=material_struct.base_material_id,
                glowing=material_struct.glowing,
                color_code=material_struct.color_code,
                skull_skin=material_struct.skull_skin,
            )
            self.created.append(item_material)
        return item_material

    def create_or_update_item(self) -> Item:
        field_names = (field.name for field in Item._meta.fields if field.name != 'id')
        item = self.caches.item.get(id=self.id)
        if item:
            created = changed = False
        else:
            item = Item(id=self.id)
            # A created item will necessarily be changed
            created = changed = True

        for field_name in field_names:
            new_value = getattr(self, field_name)
            if new_value != getattr(item, field_name, None):
                setattr(item, field_name, new_value)
                changed = True

        if changed:
            item.save()
            # A created item has necessarily been changed
            if created:
                self.created.append(item)
            else:
                self.updated.append(item)
        return item


class MinionDeserializer(ModelDeserializer):

    def __init__(self, deserialized_item: Item, *, caches: CacheStruct):
        super().__init__(caches=caches)

        self.item = deserialized_item
        self.extra_data: dict = deserialized_item.extra_data

    def create_or_update_minion_items(self):
        self._create_or_update_minion()

    def _create_or_update_minion(self) -> Minion | None:
        minion_type = self._create_or_update_minion_type()
        if not minion_type:
            return None
        generator_tier = self.extra_data['generator_tier']

        minion: Minion | None = getattr(self.item, 'minion', None)
        if minion:
            updated = False
            if minion.type != minion_type:
                minion.type = minion_type
                updated = True
            if minion.tier != generator_tier:
                minion.tier = generator_tier
                updated = True
            if updated:
                minion.save()
                self.updated.append(minion)
        else:
            minion = Minion.objects.create(
                item_ptr=self.item,
                type=minion_type,
                tier=generator_tier,
            )
            self.created.append(minion)
        return minion

    def _create_or_update_minion_type(self) -> MinionType | None:
        generator = self.extra_data.get('generator')
        if not generator:
            return None
        name = MinionType.get_name_from_item_name(self.item.name)

        minion_type = self.caches.minion_type.get(id=generator)
        if minion_type:
            if minion_type.name != name:
                minion_type.name = name
                minion_type.save()
                self.updated.append(minion_type)
        else:
            minion_type = MinionType.objects.create(
                id=generator,
                name=name,
            )
            self.caches.minion_type.update(minion_type)
            self.created.append(minion_type)
        return minion_type
