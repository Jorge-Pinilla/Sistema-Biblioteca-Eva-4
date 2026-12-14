"""Control de acceso por roles (OWASP A01: Broken Access Control)."""
import logging
from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied

logger = logging.getLogger("seguridad")


def rol_requerido(*roles):
    """Permite el acceso solo a usuarios autenticados con alguno de los roles.

    El administrador tiene todos los permisos del bibliotecario.
    """

    def decorador(vista):
        @wraps(vista)
        def envoltura(request, *args, **kwargs):
            usuario = request.user
            if not usuario.is_authenticated:
                return redirect_to_login(request.get_full_path())
            permitido = usuario.rol in roles or usuario.is_superuser
            if "BIBLIOTECARIO" in roles and usuario.rol == "ADMINISTRADOR":
                permitido = True
            if not permitido:
                logger.warning(
                    "Acceso denegado: usuario=%s rol=%s ruta=%s",
                    usuario.username, usuario.rol, request.path,
                )
                raise PermissionDenied
            return vista(request, *args, **kwargs)

        return envoltura

    return decorador


personal_requerido = rol_requerido("BIBLIOTECARIO")
administrador_requerido = rol_requerido("ADMINISTRADOR")
socio_requerido = rol_requerido("SOCIO")
