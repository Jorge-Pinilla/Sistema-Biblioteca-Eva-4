from datetime import datetime

from django.core.paginator import Paginator
from django.shortcuts import render

from usuarios.permisos import administrador_requerido

from .models import RegistroAuditoria


@administrador_requerido
def listado(request):
    registros = RegistroAuditoria.objects.select_related("usuario")
    entidad = request.GET.get("entidad", "").strip()
    desde = request.GET.get("desde", "")
    hasta = request.GET.get("hasta", "")
    if entidad:
        registros = registros.filter(entidad__iexact=entidad)
    try:
        if desde:
            registros = registros.filter(fecha_hora__date__gte=datetime.strptime(desde, "%Y-%m-%d").date())
        if hasta:
            registros = registros.filter(fecha_hora__date__lte=datetime.strptime(hasta, "%Y-%m-%d").date())
    except ValueError:
        registros = registros.none()
    pagina = Paginator(registros, 25).get_page(request.GET.get("page"))
    entidades = RegistroAuditoria.objects.values_list("entidad", flat=True).distinct().order_by("entidad")
    return render(request, "auditoria/listado.html", {
        "pagina": pagina, "entidades": entidades, "entidad": entidad, "desde": desde, "hasta": hasta,
    })
