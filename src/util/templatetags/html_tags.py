from typing import Any

from bs4 import BeautifulSoup
from django import template
from django.template.defaultfilters import stringfilter, urlize
from django.utils.html import format_html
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
def colored_text(text: Any, color_value: str, *, tag="span", classes="colored-text") -> SafeString:
    return format_html(f'<{tag} class="{classes}" style="color: {color_value};">{{}}</{tag}>', text)
