from django.urls import path

from . import views


urlpatterns = [
    path("update-from-api", views.UpdateItemsFromAPIView.as_view(), name='update_items_from_API'),
]
