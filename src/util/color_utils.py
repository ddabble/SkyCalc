from enum import Enum
from typing import Final, Optional, Self, override


class MinecraftColor(Enum):
    """
    See https://minecraft.wiki/w/Formatting_codes#Color_codes for the text/hex code values.
    """
    BLACK = ("#000000", '§0')
    DARK_BLUE = ("#0000AA", '§1')
    DARK_GREEN = ("#00AA00", '§2')
    DARK_AQUA = ("#00AAAA", '§3')
    DARK_RED = ("#AA0000", '§4')
    DARK_PURPLE = ("#AA00AA", '§5')
    GOLD = ("#FFAA00", '§6')
    GRAY = ("#AAAAAA", '§7')
    DARK_GRAY = ("#555555", '§8')
    BLUE = ("#5555FF", '§9')
    GREEN = ("#55FF55", '§a')
    AQUA = ("#55FFFF", '§b')
    RED = ("#FF5555", '§c')
    LIGHT_PURPLE = ("#FF55FF", '§d')
    YELLOW = ("#FFFF55", '§e')
    WHITE = ("#FFFFFF", '§f')

    @property
    def color_hex(self) -> str:
        hex_, _code = self.value
        return hex_

    @property
    def formatting_code(self) -> str:
        _hex, code = self.value
        return code

    @override
    def __str__(self):
        return self.color_hex

    @classmethod
    def get(cls, member_name: str) -> Self | None:
        try:
            return cls[member_name]
        except KeyError:
            return None

    @staticmethod
    def from_formatting_code(formatting_code: str) -> Optional['MinecraftColor']:
        return _MINECRAFT_COLOR_FORMATTING_CODE_LOOKUP.get(formatting_code)


_MINECRAFT_COLOR_FORMATTING_CODE_LOOKUP: Final = {
    color.formatting_code: color for color in MinecraftColor
}
