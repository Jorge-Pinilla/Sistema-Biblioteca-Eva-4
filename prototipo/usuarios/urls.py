from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

app_name = "usuarios"
urlpatterns = [
    path("ingresar/", views.Login.as_view(), name="login"),
    path("salir/", auth_views.LogoutView.as_view(), name="logout"),
    path("registro/", views.solicitar_registro, name="registro"),
    path("mi-cuenta/", views.mi_cuenta, name="mi_cuenta"),
    # RF-05 recuperación de contraseña
    path("recuperar/", views.RecuperarPassword.as_view(), name="password_reset"),
    path("recuperar/enviado/", auth_views.PasswordResetDoneView.as_view(
        template_name="usuarios/password_reset_done.html"), name="password_reset_done"),
    path("recuperar/<uidb64>/<token>/", views.RecuperarPasswordConfirmar.as_view(), name="password_reset_confirm"),
    path("recuperar/listo/", auth_views.PasswordResetCompleteView.as_view(
        template_name="usuarios/password_reset_complete.html"), name="password_reset_complete"),
    # Socios
    path("socios/", views.socios_listado, name="socios"),
    path("socios/nuevo/", views.socio_crear, name="socio_crear"),
    path("socios/<int:pk>/", views.socio_detalle, name="socio_detalle"),
    path("socios/<int:pk>/editar/", views.socio_editar, name="socio_editar"),
    path("socios/<int:pk>/aprobar/", views.socio_aprobar, name="socio_aprobar"),
    path("socios/<int:pk>/baja/", views.socio_baja, name="socio_baja"),
    # Administración
    path("personal/", views.personal_listado, name="personal"),
    path("personal/<int:pk>/estado/", views.personal_cambiar_estado, name="personal_estado"),
    path("parametros/", views.parametros, name="parametros"),
]
