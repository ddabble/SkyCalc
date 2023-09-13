from datetime import timedelta

from django.test import TestCase
from django.utils import timezone as timezone_utils

from ..models import HTMLAPIResponseCache, JSONAPIResponseCache


class APIResponseCacheModelTests(TestCase):

    # def setUp(self):
    #     superuser = User.objects.create_superuser("superuser")
    #     self.client.force_login(superuser)
    #
    #     self.populate_api_response_caches()
    #     # Populate the database with items, recipes, etc.
    #     self.client.post(reverse('update_items_from_hypixel'))
    #     self.client.post(reverse('update_items_from_wiki'))

    @staticmethod
    def populate_api_response_caches() -> None:
        expiration_duration = timedelta(minutes=30)
        last_updated = timezone_utils.now() - expiration_duration

        response_caches = []
        for model, name, url in [
            (JSONAPIResponseCache, 'Hypixel items API',
             'https://api.hypixel.net/resources/skyblock/items'),
            (JSONAPIResponseCache, 'Hypixel Bazaar API',
             'https://api.hypixel.net/skyblock/bazaar'),
            (HTMLAPIResponseCache, 'SkyBlock (unofficial) wiki minion data',
             'https://hypixel-skyblock.fandom.com/wiki/Module:Minion/Data'),
        ]:
            response_caches.append(
                model.objects.create(
                    name=name,
                    url=url,
                    last_updated=last_updated,
                    expiration_duration_minutes=expiration_duration.total_seconds() // 60,
                    response={},
                )
            )
        for response_cache in response_caches:
            response_cache.update_response_if_expired()
