from django.urls import path

from . import views


urlpatterns = [
    path("calc/", views.MinionCalculatorView.as_view(), name='minion_calculator'),
]
