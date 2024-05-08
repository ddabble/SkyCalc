from collections import defaultdict
from dataclasses import dataclass
from enum import Flag, auto
from typing import Any, Final, Optional

from django import template
from django.template.defaultfilters import floatformat
from django.utils.html import conditional_escape, format_html
from django.utils.safestring import SafeString, mark_safe

from util.color_utils import MinecraftColor
from util.misc_utils import format_num_str
from util.templatetags.html_tags import colored_text
from util.templatetags.utils import clean_whitespace
from ..models import Item, ItemTier

register = template.Library()


@register.simple_tag
def tier_colored_text(text: Any, tier: ItemTier, *, classes="tier-colored-text") -> SafeString:
    return colored_text(text, tier.color_code_display, classes=classes)


@register.simple_tag
def num_text(num: int | float, *, multiplication_suffix=True) -> SafeString:
    text = format_num_str(num, multiplication_suffix=multiplication_suffix)
    return colored_text(text, MinecraftColor.GREEN.color_hex)


class MinecraftTextFormat(Flag):
    """
    Note that this does not include each individual color formatting code -- see :class:`MinecraftColor` for those.
    """
    COLORED = auto()
    OBFUSCATED = auto()
    BOLD = auto()
    STRIKETHROUGH = auto()
    UNDERLINE = auto()
    ITALIC = auto()
    RESET = auto()

    @property
    def formatting_code(self) -> str | None:
        """
        :raise KeyError: If ``self`` is a combination of more than one flag.
        """
        code, _ = _MINECRAFT_TEXT_FORMAT__TO__DATA[self]
        return code

    @property
    def html_attrs(self) -> dict[str, str | dict[str, str]] | None:
        """
        :return: The combined HTML attributes of all the flags that ``self`` is a combination of,
                 or ``None`` if they should be reset.
        """
        simple_attrs = defaultdict(str)
        compound_attrs = defaultdict(lambda: defaultdict(str))
        for text_format in self:
            _, attrs = _MINECRAFT_TEXT_FORMAT__TO__DATA[text_format]
            if attrs is None:
                return None

            for name, value in attrs.items():
                if isinstance(value, dict):
                    for sub_name, sub_value in value.items():
                        existing_value = compound_attrs[name][sub_name]
                        compound_attrs[name][sub_name] = f"{existing_value} {sub_value}".strip()
                else:
                    existing_value = simple_attrs[name]
                    simple_attrs[name] = f"{existing_value} {value}".strip()

        return simple_attrs | compound_attrs

    @staticmethod
    def from_formatting_code(formatting_code: str) -> Optional['MinecraftTextFormat']:
        return _MINECRAFT_FORMATTING_CODE_LOOKUP.get(formatting_code)


_MINECRAFT_TEXT_FORMAT__TO__DATA: Final = {
    MinecraftTextFormat.COLORED: (None, {}),
    MinecraftTextFormat.OBFUSCATED: ('§k', {'class': "minecraft-obfuscated-text"}),
    MinecraftTextFormat.BOLD: ('§l', {'style': {"font-weight": "bold"}}),
    MinecraftTextFormat.STRIKETHROUGH: ('§m', {'style': {"text-decoration": "line-through"}}),
    MinecraftTextFormat.UNDERLINE: ('§n', {'style': {"text-decoration": "underline"}}),
    MinecraftTextFormat.ITALIC: ('§o', {'style': {"font-style": "italic"}}),
    MinecraftTextFormat.RESET: ('§r', None),
}

_MINECRAFT_FORMATTING_CODE_LOOKUP: Final = {
    format_.formatting_code: format_ for format_ in MinecraftTextFormat
}


@dataclass(kw_only=True)
class TextFormatStruct:
    text_start_index: int = None
    text_end_index: int = None
    format: MinecraftTextFormat = MinecraftTextFormat(0)
    color: MinecraftColor = None

    @property
    def html_attrs(self) -> str:
        attrs = self.format.html_attrs
        if self.color:
            attrs.setdefault('style', {})['color'] = self.color.color_hex

        attrs_str = ""
        for name, value in attrs.items():
            if name == 'style':
                assert isinstance(value, dict)
                value_str = " ".join(f"{sub_name}: {sub_value};"
                                     for sub_name, sub_value in value.items())
            else:
                assert isinstance(value, str)
                value_str = value
            attrs_str += f' {name}="{value_str}"'

        return attrs_str.strip()

    def get_text(self, complete_text: str):
        return complete_text[self.text_start_index: self.text_end_index]


@register.simple_tag
def html_from_minecraft_formatting(formatted_text: str) -> SafeString:
    def handle_found_text_format(format_: MinecraftTextFormat, format_str_index_: int, format_str_end_index_: int,
                                 color_: MinecraftColor = None) -> None:
        """
        ``format_`` should be a single flag, not a combination of multiple flags.
        """
        current_text_format = text_format_sequence[-1]
        if current_text_format.text_start_index == format_str_index_:
            # Continue using the last text format
            # (will be the case at the start of the string and when chaining multiple formatting codes)
            next_text_format = current_text_format
        else:
            # End the last text format and start a new one
            current_text_format.text_end_index = format_str_index_
            next_text_format = TextFormatStruct()
            text_format_sequence.append(next_text_format)

        next_text_format.text_start_index = format_str_end_index_
        match format_:
            case MinecraftTextFormat.RESET:
                # Reset formatting, including color
                next_text_format.format = MinecraftTextFormat(0)
                next_text_format.color = None
            case MinecraftTextFormat.COLORED:
                # Don't combine `COLORED` with any existing formatting, as color codes reset all other
                # formatting codes (see https://minecraft.wiki/w/Formatting_codes?oldid=2460544#Usage)
                next_text_format.format = format_
                next_text_format.color = color_
            case _:
                # Combine the formatting with the existing one, including continuing the same color
                next_text_format.format = current_text_format.format | format_
                next_text_format.color = current_text_format.color

    i = 0
    text_format_sequence = [TextFormatStruct(text_start_index=i)]

    # If the text doesn't contain any format strings, skip parsing
    if '§' not in formatted_text and '%%' not in formatted_text:
        i = len(formatted_text)

    # Stop if there are fewer than 2 characters left
    while i < len(formatted_text) - 1:
        if format_str_match := Item.TEXT_FORMATTING_REGEX.search(formatted_text, pos=i):
            format_str_index = format_str_match.start()
            # If the match is a verbose color name (%%color_name%%):
            if color_name := format_str_match[Item.VERBOSE_COLOR_NAME_REGEX_PARAM]:
                if color := MinecraftColor.get(color_name.upper()):
                    format_str_end_index = format_str_match.end()
                    handle_found_text_format(MinecraftTextFormat.COLORED, format_str_index, format_str_end_index, color)
                    i = format_str_end_index
                else:
                    i += 1
            # If the match is a formatting code (§x):
            elif formatting_code_char := format_str_match[Item.FORMATTING_CODE_REGEX_PARAM]:
                format_str_end_index = format_str_index + 2
                formatting_code = f'§{formatting_code_char}'
                if color := MinecraftColor.from_formatting_code(formatting_code):
                    handle_found_text_format(MinecraftTextFormat.COLORED, format_str_index, format_str_end_index, color)
                    i = format_str_end_index
                elif text_format := MinecraftTextFormat.from_formatting_code(formatting_code):
                    handle_found_text_format(text_format, format_str_index, format_str_end_index)
                    i = format_str_end_index
                else:
                    i += 1
        # No more formatting remains, so break
        else:
            break

    # The last TextFormatStruct's end index is not set inside the loop above, so set it here
    text_format_sequence[-1].text_end_index = len(formatted_text)

    text_html_parts = []
    for text_format in text_format_sequence:
        html_attrs = text_format.html_attrs
        text = text_format.get_text(formatted_text)
        if html_attrs:
            html_part = format_html(f"<span {html_attrs}>{{}}</span>", text)
        else:
            html_part = conditional_escape(text)
        text_html_parts.append(html_part)

    return mark_safe(
        f'<span class="minecraft-text">{"".join(text_html_parts)}</span>'
    )


@register.simple_tag
@clean_whitespace
def item_text(item: Item, *, popup_link=True, text_suffix="") -> SafeString:
    item_html = tier_colored_text(html_from_minecraft_formatting(item.name), item.tier)
    if text_suffix:
        item_html = mark_safe(f"{item_html}{text_suffix}")
    if not popup_link:
        return item_html
    else:
        return format_html(f"""
            <a class="item-popup-link" href="javascript:void(0);"
               data-url="{item.get_absolute_url()}">{{}}</a>
        """, item_html)


@register.simple_tag
def num_items_text(num: int | float, item: Item, *, item_html="", popup_link=True) -> SafeString:
    """
    :param num:
    :param item:
    :param item_html: If provided, this string will be used as the text/HTML for the item itself (not the number),
           and the value of ``item`` will be ignored.
    :param popup_link: Will be passed to ``item_text()``.
    """
    if not item_html:
        item_html = item_text(item, popup_link=popup_link)
    return mark_safe(f'<span class="no-wrap">{num_text(num)} {item_html}</span>')


@register.simple_tag
def coin_text(coins: int | float, *, classes="no-wrap coins-text") -> SafeString:
    num_str = floatformat(coins, "-1g" if abs(coins) < 100 else "0g")
    coins_str = "coin" if coins == 1 else "coins"
    return mark_safe(f'<span class="{classes}">{num_str} {coins_str}</span>')
