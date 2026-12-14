from django.conf import settings
from django.contrib import admin
from django.urls import include, path

from . import views

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path(settings.ADMIN_URL, admin.site.urls),
    path("cuentas/", include("usuarios.urls")),
    path("catalogo/", include("catalogo.urls")),
    path("circulacion/", include("circulacion.urls")),
    path("reportes/", include("reportes.urls")),
    path("auditoria/", include("auditoria.urls")),
    path("incidencias/", include("incidencias.urls")),
]

handler403 = "config.views.error_403"
handler404 = "config.views.error_404"
handler500 = "config.views.error_500"
