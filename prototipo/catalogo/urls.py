from django.urls import path

from . import views

app_name = "catalogo"
urlpatterns = [
    path("", views.buscar, name="buscar"),
    path("titulos/nuevo/", views.titulo_crear, name="titulo_crear"),
    path("titulos/<int:pk>/", views.titulo_detalle, name="titulo_detalle"),
    path("titulos/<int:pk>/editar/", views.titulo_editar, name="titulo_editar"),
    path("titulos/<int:pk>/eliminar/", views.titulo_eliminar, name="titulo_eliminar"),
    path("titulos/<int:pk>/ejemplares/nuevo/", views.ejemplar_crear, name="ejemplar_crear"),
    path("ejemplares/<int:pk>/estado/", views.ejemplar_estado, name="ejemplar_estado"),
    path("ejemplares/<int:pk>/eliminar/", views.ejemplar_eliminar, name="ejemplar_eliminar"),
]
