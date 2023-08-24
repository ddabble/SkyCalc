from django import template
from django.template.defaultfilters import floatformat
from django.utils.safestring import SafeString, mark_safe

register = template.Library()


@register.simple_tag
def boost_text(boost_multiplier: float, *, classes="boost-text") -> SafeString:
    if boost_multiplier == 1:
        return mark_safe("")

    boost_percentage = 100 * (boost_multiplier - 1)
    boost_str = floatformat(boost_percentage, "0g")
    if boost_percentage > 0:
        boost_str = f"+{boost_str}"
    return mark_safe(f'<br/>\n<span class="{classes}">{boost_str}% boost</span>')
