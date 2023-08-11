from collections.abc import Sequence

from django.db.models import QuerySet
from django.utils.html import escape, format_html_join
from django.utils.safestring import SafeString, mark_safe


# Code based on
# https://github.com/MAKENTNU/web/blob/a90ac79f5756721c9a3864658a87fa62633dbc6c/src/util/html_utils.py#L35-L53
def block_join(object_collection: Sequence | QuerySet, sep="<b>&bull;</b>", multiline=True) -> SafeString:
    if len(object_collection) == 0:
        return mark_safe("")

    tag = '<div style="display: inline-block; white-space: nowrap;">'
    if multiline:
        return format_html_join(
            mark_safe("<br>"), f"{tag}{sep}" + " {}</div>",
            ((str(obj),) for obj in object_collection)
        )
    else:
        if len(object_collection) > 1:
            everything_except_first = format_html_join(
                "", f" {tag}{sep}" + " {}</div>",
                ((str(obj),) for obj in object_collection[1:])
            )
        else:
            everything_except_first = ""
        return mark_safe(tag) + escape(object_collection[0]) + mark_safe("</div>") + everything_except_first
