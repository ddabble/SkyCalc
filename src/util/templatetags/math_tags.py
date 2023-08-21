from django import template
from django.template.defaultfilters import stringfilter
from roman import toRoman

register = template.Library()


@register.filter(is_safe=True)
@stringfilter
def romanize(value: str) -> str:
    return toRoman(int(value))
