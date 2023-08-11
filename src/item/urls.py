from django.urls import path

from . import views


urlpatterns = [
    path("update-from-hypixel/", views.UpdateItemsFromHypixelAPIView.as_view(), name='update_items_from_hypixel'),
    path("update-from-wiki/", views.UpdateItemsFromWikiView.as_view(), name='update_items_from_wiki'),
]
