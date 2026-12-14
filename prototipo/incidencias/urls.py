from django.urls import path

from . import views

app_name = "incidencias"
urlpatterns = [
    path("", views.listado, name="listado"),
    path("reportar/", views.reportar, name="reportar"),
    path("<int:pk>/", views.detalle, name="detalle"),
]
