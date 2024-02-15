from django.urls import path

from . import views


urlpatterns = [
    path("update-from-hypixel/", views.UpdateItemsFromHypixelAPIView.as_view(), name='update_items_from_hypixel'),
    path("update-from-wiki/", views.UpdateItemsFromWikiView.as_view(), name='update_items_from_wiki'),

    # DEV: Paths consisting of a single segment must be placed above this path
    path("<str:pk>/", views.ItemDetailView.as_view(), name='item_detail'),
]
