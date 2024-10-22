import enum
from enum import Enum, StrEnum
from functools import cache, cached_property
from typing import Final, Self, TypeVar, override

from lupa import LuaRuntime

from item.models import Item, ItemConversionBase, ItemConversionThroughBase, Recipe
from minion.models import Minion, MinionItemConversion, MinionItemType, MinionProductionItem, MinionType
from util.model_utils import update_if_different
from .caching import ItemConversionCache, LazyCacheStruct
from .hypixel import ChangedObjectsStruct, ModelDeserializer


ItemConversionBaseT = TypeVar('ItemConversionBaseT', bound=ItemConversionBase)

# The keys are names that are either not unique or don't exist (exactly) in the database
LUA_TABLE_ITEM_NAME__TO__ITEM_ID: Final = {
    'Brown Mushroom': 'BROWN_MUSHROOM',
    'Cactus': 'CACTUS',
    'Clay': 'CLAY_BALL',
    'Clay (block)': 'CLAY',
    'Enchanted Clownfish': 'ENCHANTED_CLOWNFISH',
    'Enchanted Mushroom': None,  # Shorthand for both types of mushroom, so ignore
    'French Fries': None,  # Removed item
    'Hay Bale': 'HAY_BLOCK',
    'Melon': 'MELON',
    'Melon (block)': 'MELON_BLOCK',
    'Mushroom': None,  # Shorthand for both types of mushroom, so ignore
    'Quartz': 'QUARTZ',
}

# ({<input item>, ...}, <output item>): ([(<num>, <input item>), ...], <num output items>, <output item>)
LUA_TABLE_REPLACEMENT_RECIPES_DICT: Final[dict[
    tuple[frozenset[str], str], tuple[list[tuple[int, str]], int, str] | tuple[None, None, None]
]] = {
    # Original recipe from the wiki: 1x Carrot + 0.89x Gold Ingot -> 1x Golden Carrot
    (frozenset(['Carrot', 'Gold Ingot']), 'Golden Carrot'): (
        [(1, 'Carrot'), (9, 'Gold Nugget')], 1, 'Golden Carrot',
    ),
    # Original recipe from the wiki: 0.5x Blaze Rod -> 1x Blaze Powder
    (frozenset(['Blaze Rod']), 'Blaze Powder'): (
        [(1, 'Blaze Rod')], 2, 'Blaze Powder',
    ),
    # Original recipe from the wiki: 160x Cactus -> 1x Enchanted Cactus Green
    # (should be ignored, since the actual recipe is 160x Cactus Green -> 1x Enchanted Cactus Green)
    (frozenset(['Cactus']), 'Enchanted Cactus Green'): (
        None, None, None,
    ),
    # Original recipe from the wiki: 160x Enchanted Mithril -> 1x Refined Mithril
    # (should be ignored, since this is made through the forge, not on a crafting bench)
    (frozenset(['Enchanted Mithril']), 'Refined Mithril'): (
        None, None, None,
    ),
}


class DropConditionType(Enum):
    HAS_MINION_PRODUCTION_ITEMS = enum.auto()
    HAS_NORMAL_COMPACTING_RECIPES = enum.auto()
    HAS_SUPER_COMPACTING_RECIPES = enum.auto()
    HAS_MINION_ITEM_CONVERSIONS = enum.auto()
    SHOULD_IGNORE = enum.auto()


class DropCondition(StrEnum):
    NONE = 'none'
    COMPACTOR = 'compactor'
    SC3000 = 'sc3000'  # Super Compactor 3000
    COMPACTOR_SC3000 = 'compactor_sc3000'
    SMELTER = 'smelter'
    SMELTER_COMPACTOR = 'smelter_compactor'
    SMELTER_SC3000 = 'smelter_sc3000'
    FLINT_SHOVEL = 'flintshovel'
    FLINT_SHOVEL_SC3000 = 'flintshovel_sc3000'
    ENCHANTED_EGG = 'enchantedegg'
    ENCHANTED_EGG_SC3000 = 'enchantedegg_sc3000'
    LEGENDARY_INFERNO_FUEL = 'legendaryinfernofuel'
    HUNTER_KNIFE = 'hunterknife'  # Ignore (used to make the Potato Minion produce the since-removed French Fries)

    @cached_property
    def type(self) -> DropConditionType | None:
        if self == self.NONE:
            return DropConditionType.HAS_MINION_PRODUCTION_ITEMS
        if self in self._get_conditions_having_normal_compacting_recipes():
            return DropConditionType.HAS_NORMAL_COMPACTING_RECIPES
        if self in self._get_conditions_having_super_compacting_recipes():
            return DropConditionType.HAS_SUPER_COMPACTING_RECIPES
        if self in self._get__condition__to__minion_item_type_name__dict():
            return DropConditionType.HAS_MINION_ITEM_CONVERSIONS
        if self.should_ignore():
            return DropConditionType.SHOULD_IGNORE
        return None

    def get_recipe_compacting_choice(self) -> Recipe.CompactingChoice:
        return {
            DropConditionType.HAS_NORMAL_COMPACTING_RECIPES: Recipe.CompactingChoice.NORMAL,
            DropConditionType.HAS_SUPER_COMPACTING_RECIPES: Recipe.CompactingChoice.SUPER,
        }[self.type]

    def minion_item_conversions__have__from_items(self) -> bool:
        return self in {
            self.SMELTER,
            self.FLINT_SHOVEL,
        }

    def get_minion_item_type_name(self) -> str:
        return self._get__condition__to__minion_item_type_name__dict()[self]

    def should_ignore(self) -> bool:
        return self == self.HUNTER_KNIFE

    @classmethod
    @cache
    def _get_conditions_having_normal_compacting_recipes(cls) -> set[Self]:
        condition: DropCondition
        return {
            condition for condition in cls
            if 'COMPACTOR' in condition.name and 'SC3000' not in condition.name
        }

    @classmethod
    @cache
    def _get_conditions_having_super_compacting_recipes(cls) -> set[Self]:
        condition: DropCondition
        return {
            condition for condition in cls
            if 'SC3000' in condition.name
        }

    @classmethod
    @cache
    def _get__condition__to__minion_item_type_name__dict(cls) -> dict[Self, str]:
        return {
            cls.SMELTER: 'Smelter',
            cls.FLINT_SHOVEL: 'Flint Shovel',
            cls.ENCHANTED_EGG: 'Enchanted Egg',
            cls.LEGENDARY_INFERNO_FUEL: 'Legendary Inferno Minion Fuel',
        }


def deserialize_and_update_objects(
        *, minion_data_lua_response: str, model_caches: LazyCacheStruct
) -> ChangedObjectsStruct:
    """
    Deserializes the response from `Hypixel's items API <https://api.hypixel.net/resources/skyblock/items>`_
    by creating/updating model objects based on the contents.

    :return: A tuple of the created and updated model objects ``(created, updated)``.
    """
    changed_objs_struct = ChangedObjectsStruct()

    minion_data_deserializer = MinionDataDeserializer(
        minion_data_lua_response=minion_data_lua_response,
        model_caches=model_caches,
    )
    minion_data_deserializer.create_or_update_minion_objects()

    changed_objs_struct.created.extend(minion_data_deserializer.created)
    changed_objs_struct.updated.extend(minion_data_deserializer.updated)
    changed_objs_struct.deleted.extend(minion_data_deserializer.deleted)

    return changed_objs_struct


class MinionDataDeserializer(ModelDeserializer):

    @override
    def __init__(self, minion_data_lua_response: str, *, model_caches: LazyCacheStruct):
        super().__init__(model_caches=model_caches)

        lua_table_code = minion_data_lua_response
        lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua_minion_table = lua.eval(lua_table_code)

    def create_or_update_minion_objects(self) -> None:
        for minion_table_key, minion_data_table in self.lua_minion_table.items():
            minion_type = self._get_minion_type_from_lua_table_minion_name(minion_table_key)

            # All recipes in the 'recipes' data table should be contained within 'drops';
            # it does however contain a few extra recipes that can potentially be useful to deserialize
            self.deserialize_recipes_table(minion_data_table['recipes'])
            self.deserialize_drops_table(minion_data_table['drops'], minion_type)
            self.deserialize_stats_table(minion_data_table['stats'], minion_type)
            # The 'items' data table does not need to be deserialized, as 'drops' contains the same info, just more

    def deserialize_recipes_table(self, recipes_table) -> None:
        output_item_str: str
        for output_item_str, input_item_table in recipes_table.items():
            num_output_items = 1  # The number of output items is implicitly given to be 1
            input_num__and__item_str__tuples: list[tuple[int, str]] = [
                (input_item_data[2], input_item_data[1])
                for _index, input_item_data in input_item_table.items()
            ]
            if replacement_recipe := self._get_lua_table_replacement_recipe(input_num__and__item_str__tuples,
                                                                            output_item_str):
                if replacement_recipe == (None, None, None):
                    # The recipe does not exist or should be ignored
                    continue
                input_num__and__item_str__tuples, num_output_items, output_item_str = replacement_recipe

            self._create_or_update_item_conversion_obj(
                model=Recipe,
                cache=self.model_caches.recipe,
                input_num__and__item__tuples=[
                    (num, self._get_item_from_lua_table_item_name(item_str))
                    for num, item_str in input_num__and__item_str__tuples
                ],
                output_item=self._get_item_from_lua_table_item_name(output_item_str),
                num_output_items=num_output_items,
            )

    def deserialize_drops_table(self, drops_table, minion_type: MinionType) -> None:
        # This should get the prefetched `production_items_through__item`
        minion_type = self.model_caches.minion_type.get(pk=minion_type.pk)
        item_to_production_item = {
            prod_item.item: prod_item for prod_item in minion_type.production_items_through.all()
        }
        deserialized_production_items = set()

        drop_condition_str: str
        for drop_condition_str, drops_item_table in drops_table.items():
            for _index, item_data_table in drops_item_table.items():
                item_str: str = item_data_table['item']
                item = self._get_item_from_lua_table_item_name(item_str)
                if not item:
                    # The item does not exist or should be ignored
                    continue
                num_items: int | float = item_data_table['avg'] or 1  # Assuming 1 if not present

                drop_condition = DropCondition(drop_condition_str)
                match drop_condition.type:
                    case DropConditionType.SHOULD_IGNORE:
                        pass
                    case DropConditionType.HAS_MINION_PRODUCTION_ITEMS:
                        if production_item := item_to_production_item.get(item):
                            if update_if_different(production_item, num_items=num_items):
                                self.updated.append(production_item)
                        else:
                            production_item = MinionProductionItem.objects.create(
                                item=item,
                                minion_type=minion_type,
                            )
                            item_to_production_item[item] = production_item
                            self.created.append(production_item)

                        deserialized_production_items.add(production_item)

                    case (DropConditionType.HAS_NORMAL_COMPACTING_RECIPES
                          | DropConditionType.HAS_SUPER_COMPACTING_RECIPES):
                        self._create_or_update_item_conversion_obj(
                            model=Recipe,
                            cache=self.model_caches.recipe,
                            input_num__and__item__tuples=[self._get__from_num_items__and__from_item(item_data_table)],
                            output_item=item,
                            num_output_items=num_items,
                            compacting=drop_condition.get_recipe_compacting_choice(),
                        )
                    case DropConditionType.HAS_MINION_ITEM_CONVERSIONS:
                        if drop_condition.minion_item_conversions__have__from_items():
                            input_num__and__item__tuples = [self._get__from_num_items__and__from_item(item_data_table)]
                        else:
                            input_num__and__item__tuples = []
                        self._create_or_update_item_conversion_obj(
                            model=MinionItemConversion,
                            cache=self.model_caches.minion_item_conversion,
                            input_num__and__item__tuples=input_num__and__item__tuples,
                            output_item=item,
                            num_output_items=num_items,
                            for_minion_item_type=self._get__minion_item_type__from__drop_condition(drop_condition),
                        )

        production_items_to_remove = set(item_to_production_item.values()) - deserialized_production_items
        for production_item in production_items_to_remove:
            production_item.delete()
            self.deleted.append(production_item)

    def deserialize_stats_table(self, stats_table, minion_type: MinionType) -> None:
        for index, stats_data_table in stats_table.items():
            minion_tier: int = index  # The index is 1-based
            cooldown_seconds: int | float = stats_data_table['tba']
            storage: int = stats_data_table['storage']

            minion = self.model_caches.minion.get(type=minion_type, tier=minion_tier)
            if minion:
                if update_if_different(minion, cooldown_seconds=cooldown_seconds, storage=storage):
                    self.updated.append(minion)
            else:
                raise Minion.DoesNotExist(f"Minion with type '{minion_type}' and tier '{minion_tier}' was not found")

    def _get_minion_type_from_lua_table_minion_name(self, minion_table_key: str) -> MinionType:
        minion_type_name = f'{minion_table_key} Minion'
        minion_type = self.model_caches.minion_type__name.get(lowercase_name=minion_type_name.lower())
        if not minion_type:
            raise MinionType.DoesNotExist(f"Minion type with name '{minion_type_name}' was not found")
        return minion_type

    @staticmethod
    def _get_lua_table_replacement_recipe(
            input_num__and__item_str__tuples: list[tuple[int, str]],
            output_item_str: str
    ) -> tuple[list[tuple[int, str]], int, str] | tuple[None, None, None] | None:
        """
        :return: ``None`` if no replacement recipe was found;
                 ``(None, None, None)`` if the input recipe does not exist or should be ignored;
                 ``(input_num__and__item_str__tuples, num_output_items, output_item_str)`` otherwise.
        """
        input_items_set = frozenset(item_str for _num, item_str in input_num__and__item_str__tuples)
        return LUA_TABLE_REPLACEMENT_RECIPES_DICT.get((input_items_set, output_item_str))

    def _get__from_num_items__and__from_item(self, item_data_table) -> tuple[int, Item | None]:
        from_table = item_data_table['from']
        from_num_items: int = from_table['num']
        from_item_str: str = from_table['item']
        from_item = self._get_item_from_lua_table_item_name(from_item_str)
        return from_num_items, from_item

    def _get_item_from_lua_table_item_name(self, item_name: str) -> Item | None:
        if item_name in LUA_TABLE_ITEM_NAME__TO__ITEM_ID:
            item_id = LUA_TABLE_ITEM_NAME__TO__ITEM_ID[item_name]
            if item_id is None:
                # The item was removed or should be ignored
                return None
            item = self.model_caches.item.get(pk=item_id)
        else:
            item = self.model_caches.item__name.get(lowercase_name=item_name.lower())

        if not item:
            raise ValueError(f"The item name '{item_name}' was not found (or registered as duplicate/nonexistent)")
        return item

    def _create_or_update_item_conversion_obj(self, *, model: type[ItemConversionBaseT], cache: ItemConversionCache,
                                              input_num__and__item__tuples: list[tuple[int, Item | None]],
                                              output_item: Item | None, num_output_items: int,
                                              **extra_model_fields) -> ItemConversionBaseT | None:
        input_items = [item for num, item in input_num__and__item__tuples]
        if not output_item or not all(input_items):
            # One or more of the items do not exist or should be ignored
            return None

        item_conversion = cache.get(input_items=input_items, output_item=output_item)
        if item_conversion:
            if update_if_different(item_conversion, num_output_items=num_output_items, **extra_model_fields):
                self.updated.append(item_conversion)

            # Update the through model objects of the input items
            existing_input_items_through = getattr(item_conversion, cache.prefetched__input_items_through__name).all()
            input_item_through: ItemConversionThroughBase
            existing_input_items_dict = {
                input_item_through.item: input_item_through
                for input_item_through in existing_input_items_through
            }
            for num, input_item in input_num__and__item__tuples:
                input_item_through = existing_input_items_dict[input_item]
                if update_if_different(input_item_through, num_items=num):
                    self.updated.append(input_item_through)
        else:
            item_conversion = model.objects.create(
                num_output_items=num_output_items,
                output_item=output_item,
                **extra_model_fields,
            )
            for num, input_item in input_num__and__item__tuples:
                item_conversion.input_items.add(
                    input_item, through_defaults={'num_items': num},
                )
            cache.update(item_conversion)
            self.created.append(item_conversion)
        return item_conversion

    def _get__minion_item_type__from__drop_condition(self, condition: DropCondition) -> MinionItemType:
        minion_item_type_name = condition.get_minion_item_type_name()
        minion_item_type = self.model_caches.minion_item_type.get(name=minion_item_type_name)
        if not minion_item_type:
            raise MinionItemType.DoesNotExist(f"Minion item type with name '{minion_item_type_name}' was not found")
        return minion_item_type
