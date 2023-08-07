from urllib.request import urlopen

from bs4 import BeautifulSoup
from lupa import LuaRuntime

from item.models import Item
from minion.models import MinionProductionItem, MinionType


# The keys are names that are either not unique or don't exist (exactly) in the database
LUA_TABLE_ITEM_NAME__TO__ITEM_ID = {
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


def get_minion_type_from_lua_table_minion_name(minion_name: str) -> MinionType:
    return MinionType.objects.get(name__iexact=f"{minion_name} Minion")


def get_item_from_lua_table_item_name(item_name: str) -> Item | None:
    if item_name in LUA_TABLE_ITEM_NAME__TO__ITEM_ID:
        item_id = LUA_TABLE_ITEM_NAME__TO__ITEM_ID[item_name]
        if item_id is None:
            # The item was removed or should be ignored
            return None
        return Item.objects.get(id=item_id)

    try:
        return Item.objects.get(name__iexact=item_name)
    except Exception as e:
        raise ValueError(f"The item name '{item_name}' was not found (or registered as duplicate/nonexistent)") from e


def parse_minion_data():
    with urlopen("https://hypixel-skyblock.fandom.com/wiki/Module:Minion/Data") as file_response:
        response = file_response.read().decode()

    soup = BeautifulSoup(response, 'html.parser')
    lua_script = soup.find("main").find(id="content").find("pre", class_="mw-code").get_text()

    lua_table_code = lua_script.strip().removeprefix('return').strip()
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua_minion_table = lua.eval(lua_table_code)
    deserialize_lua_minion_table(lua_minion_table)


def deserialize_lua_minion_table(lua_minion_table):
    for minion_table_key, minion_data_table in lua_minion_table.items():
        minion_type = get_minion_type_from_lua_table_minion_name(minion_table_key)

        deserialize_drops_table(minion_data_table['drops'], minion_type)
        deserialize_recipes_table(minion_data_table['recipes'], minion_type)
        deserialize_stats_table(minion_data_table['stats'], minion_type)


def deserialize_drops_table(drops_table, minion_type: MinionType):
    item_condition: str
    for item_condition, drops_item_table in drops_table.items():
        for _index, item_data_table in drops_item_table.items():
            item_str: str = item_data_table['item']
            item = get_item_from_lua_table_item_name(item_str)
            if not item:
                continue
            num_items: int | float = item_data_table['avg'] or 1  # Assuming 1 if not present

            match item_condition:
                case 'none':
                    # TODO: cache
                    production_item, _created = MinionProductionItem.objects.get_or_create(
                        item=item,
                        minion_type=minion_type,
                    )
                    if production_item.num_items != num_items:
                        production_item.num_items = num_items
                        production_item.save()
                    # TODO: append to created/updated

            if 'from' in item_data_table:
                from_table = item_data_table['from']
                from_item: str = from_table['item']
                get_item_from_lua_table_item_name(from_item)
                from_num: int = from_table['num']


def deserialize_recipes_table(recipes_table, minion_type: MinionType):
    output_item: str
    for output_item, input_item_table in recipes_table.items():
        get_item_from_lua_table_item_name(output_item)
        for _index, input_item_data in input_item_table.items():
            input_item: str = input_item_data[1]
            get_item_from_lua_table_item_name(input_item)
            input_num: int = input_item_data[2]


def deserialize_stats_table(stats_table, minion_type: MinionType):
    for index, stat_data_table in stats_table.items():
        minion_tier: int = index  # The index is 1-based
        cooldown_seconds: int | float = stat_data_table['tba']
        storage: int = stat_data_table['storage']
