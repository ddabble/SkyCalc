from item.views import UpdateItemsFromHypixelAPIView, UpdateItemsFromWikiView
from util.templatetags.datetime_tags import year_wise_long_datetime
from .models import JSONAPIResponseCache


def common_context_variables(request):
    bazaar_cache = JSONAPIResponseCache.HYPIXEL_BAZAAR_API

    return {
        'user_can_update_items_from_hypixel': UpdateItemsFromHypixelAPIView.user_has_permission(request.user),
        'user_can_update_items_from_wiki': UpdateItemsFromWikiView.user_has_permission(request.user),
        'bazaar_cache_last_updated_message': (
            f"The Bazaar cache was updated {bazaar_cache.time_since_last_update__display} ago"
            f" (at {year_wise_long_datetime(bazaar_cache.last_updated)})."
        ),
    }
