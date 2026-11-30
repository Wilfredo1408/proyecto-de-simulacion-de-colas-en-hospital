from django.urls import path

from . import views

urlpatterns = [
    path("", views.simular, name="simular"),
    path("comparar/", views.comparar, name="comparar"),
    path("triaje/", views.triaje, name="triaje"),
    path("historial/", views.historial, name="historial"),
    path("gestion/", views.gestion, name="gestion"),
    path("vendor/plotly.min.js", views.plotly_js, name="plotly_js"),
    path("entrevista/", views.entrevista, name="entrevista"),
]