import json
import re
from base64 import b64decode
from typing import Final

from item.models import Material


SKIN_URL_UUID_REGEX_PARAM: Final = 'uuid'
SKIN_URL_UUID_REGEX: Final = re.compile(fr"(?P<{SKIN_URL_UUID_REGEX_PARAM}>[0-9a-f]+)/?$")


def convert_rgb_to_hex(rgb: str) -> str:
    """
    Converts a string like ``"255,3,160"`` to a string like ``"FF03A0"``.
    """
    r_hex, g_hex, b_hex = [
        hex(int(c)).removeprefix('0x').ljust(2, '0')
        for c in rgb.split(',')
    ]
    return f"{r_hex}{g_hex}{b_hex}"


def skull_skin_dict_from_material(material: Material) -> dict | None:
    if not material.skull_skin:
        return None

    skull_skin = material.skull_skin["value"]
    # `b64decode()` raises an error if the Base64 string's padding is incorrect,
    # so add the max amount of extra padding (see https://stackoverflow.com/a/49459036)
    skull_skin_with_extra_padding = f"{skull_skin}=="
    skull_skin_json = b64decode(skull_skin_with_extra_padding).decode()
    return json.loads(skull_skin_json)


def skull_skin_url_from_dict(skull_skin_dict: dict) -> str:
    skin_url = skull_skin_dict['textures']['SKIN']['url']
    skin_uuid = SKIN_URL_UUID_REGEX.search(skin_url)[SKIN_URL_UUID_REGEX_PARAM]
    # Based on https://hypixel.net/threads/how-does-the-hypixel-api-skull-item-work-js.4635560/#post-33466163
    return f"https://sky.shiiyu.moe/head/{skin_uuid}"
