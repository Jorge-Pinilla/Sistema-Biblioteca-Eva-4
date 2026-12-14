from django.shortcuts import render

from catalogo.models import Ejemplar, Titulo


def inicio(request):
    contexto = {
        "total_titulos": Titulo.objects.count(),
        "total_disponibles": Ejemplar.objects.filter(estado=Ejemplar.Estado.DISPONIBLE).count(),
    }
    return render(request, "inicio.html", contexto)


# Manejo de errores: páginas propias que no exponen detalles internos (OWASP A05).
def error_403(request, exception=None):
    return render(request, "errores/403.html", status=403)


def error_404(request, exception=None):
    return render(request, "errores/404.html", status=404)


def error_500(request):
    return render(request, "errores/500.html", status=500)
