from django.urls import path

from . import views

urlpatterns = [
    path("", views.simular, name="simular"),
    path("comparar/", views.comparar, name="comparar"),
]