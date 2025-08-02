from django.urls import path

from .views import (
    composter as composter_views,
    forging as forging_views,
    minion as minion_views,
    npc_shop as npc_shop_views,
)


urlpatterns = [
    path("minion-table/", minion_views.MinionTableView.as_view(), name='minion_table'),
    path("composter/", composter_views.ComposterOrganicMatterView.as_view(), name='composter_organic_matter'),
    path("bazaar-to-npc/", npc_shop_views.BazaarToNPCView.as_view(), name='bazaar_to_npc'),
    path("forging/", forging_views.ForgingView.as_view(), name='forging'),
]
