import json
from typing import Any

from bs4 import BeautifulSoup
from django import template
from django.template.defaultfilters import stringfilter, urlize
from django.utils.html import format_html, strip_spaces_between_tags
from django.utils.safestring import SafeString, mark_safe

register = template.Library()


@register.filter(is_safe=True)
@stringfilter
def append(value, arg) -> str:
    return f"{value}{arg}"


# Code based on
# https://github.com/MAKENTNU/web/blob/a90ac79f5756721c9a3864658a87fa62633dbc6c/src/util/templatetags/html_tags.py#L9-L17
@register.filter(is_safe=True, needs_autoescape=True)
@stringfilter
def urlize_target_blank(value, autoescape=True) -> SafeString:
    text: SafeString = urlize(value, autoescape=autoescape)
    text_soup = BeautifulSoup(text, 'html.parser')
    for a_tag in text_soup.find_all("a"):
        a_tag['target'] = "_blank"
    return mark_safe(str(text_soup))


# Code based on
# https://github.com/MAKENTNU/web/blob/a90ac79f5756721c9a3864658a87fa62633dbc6c/src/util/templatetags/html_tags.py#L20-L25
@register.simple_tag
def anchor_tag(href: str, text: Any, *, target_blank=True, classes: str = None) -> SafeString:
    extra_attrs = f'class="{classes}"' if classes else ""
    if target_blank:
        extra_attrs = f'{extra_attrs} target="_blank"'
    return format_html(f'<a href="{href}"{extra_attrs}>{{}}</a>', text)


@register.simple_tag
def pre_tag(json_dict: dict, *, max_width: str = None, max_num_lines: int = None, line_height_px=16,
            details_tag_summary: str = None) -> SafeString:
    """
    :param json_dict: A ``dict`` that will be serialized to JSON and placed inside the ``<pre>`` tag.
    :param max_width: A `CSS length <https://developer.mozilla.org/en-US/docs/Web/CSS/length>`_.
           If provided, the ``<pre>`` tag will get a ``style`` attribute with inline CSS properties so that
           the tag's contents will be placed within a resizable, scrollable box if wider than the provided value.
    :param max_num_lines: Same as ``max_width``, but for the number of displayed lines, and height instead of width.
    :param line_height_px: [Only takes effect if ``max_num_lines`` is provided.]
    :param details_tag_summary: If provided, the ``<pre>`` tag will be wrapped in a ``<details>`` tag with this
           summary text.
    """

    def get_pre_tag_attrs():
        pre_tag_attrs = ""
        if max_width or max_num_lines:
            style_text = f"overflow: auto;"
            if max_width:
                style_text += f" width: {max_width};"
            if max_num_lines:
                num_total_lines = prettified_json.count("\n") + 1
                num_displayed_lines = min(num_total_lines, max_num_lines)
                style_text += (f" height: {num_displayed_lines * line_height_px}px;"
                               f" line-height: {line_height_px}px;")

            resize = ("both" if max_width else "vertical") if max_num_lines else "horizontal"
            style_text += f" resize: {resize}"

            pre_tag_attrs = f'style="{style_text}"'
        return pre_tag_attrs

    prettified_json = json.dumps(json_dict, indent=4, ensure_ascii=False)
    pre_tag_ = format_html(f"<pre {get_pre_tag_attrs()}>{{}}</pre>", prettified_json)
    if details_tag_summary is None:
        return pre_tag_

    details_tag = format_html(f"""<details>
        <summary>{{}}</summary>
        {pre_tag_}
    </details>""", details_tag_summary)
    return mark_safe(strip_spaces_between_tags(details_tag))


@register.simple_tag
def colored_text(text: Any, color_value: str, *, tag="span", classes="colored-text") -> SafeString:
    return format_html(f'<{tag} class="{classes}" style="color: {color_value};">{{}}</{tag}>', text)
