from django.urls import path

from .views import minion as minion_views


urlpatterns = [
    path("minion-table/", minion_views.MinionTableView.as_view(), name='minion_table'),
]
