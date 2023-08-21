from django.urls import path

from . import views


urlpatterns = [
    path("minion-table/", views.MinionTableView.as_view(), name='minion_table'),
]
