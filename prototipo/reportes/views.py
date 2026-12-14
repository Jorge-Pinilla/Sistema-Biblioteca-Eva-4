import csv
from datetime import datetime, timedelta

from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from usuarios.permisos import personal_requerido

from . import servicios


def _periodo(request):
    """Lee y valida el período desde/hasta (por defecto, últimos 30 días)."""
    hoy = timezone.localdate()
    try:
        desde = datetime.strptime(request.GET.get("desde", ""), "%Y-%m-%d").date()
    except ValueError:
        desde = hoy - timedelta(days=30)
    try:
        hasta = datetime.strptime(request.GET.get("hasta", ""), "%Y-%m-%d").date()
    except ValueError:
        hasta = hoy
    if desde > hasta:
        messages.warning(request, "La fecha 'desde' era posterior a 'hasta'; se intercambiaron.")
        desde, hasta = hasta, desde
    return desde, hasta


@personal_requerido
def panel(request):
    desde, hasta = _periodo(request)
    return render(request, "reportes/panel.html", {
        "desde": desde, "hasta": hasta,
        "mas_prestados": servicios.libros_mas_prestados(desde, hasta),
        "socios_vigentes": servicios.socios_con_prestamos_vigentes(),
        "concurrentes": servicios.socios_mas_prestamos_concurrentes(),
    })


@personal_requerido
def historial(request):
    desde, hasta = _periodo(request)
    prestamos = servicios.historial_prestamos(desde, hasta)
    if request.GET.get("formato") == "csv":
        respuesta = HttpResponse(content_type="text/csv; charset=utf-8")
        respuesta["Content-Disposition"] = f'attachment; filename="historial_{desde}_{hasta}.csv"'
        respuesta.write("﻿")
        escritor = csv.writer(respuesta, delimiter=";")
        escritor.writerow(["Fecha préstamo", "Vencimiento", "Devolución", "Título", "Ejemplar", "Socio", "Registrado por"])
        for p in prestamos:
            escritor.writerow([p.fecha_prestamo, p.fecha_vencimiento, p.fecha_devolucion or "",
                               _sin_formula(p.ejemplar.titulo.nombre), p.ejemplar.codigo,
                               _sin_formula(p.socio.usuario.get_full_name()), p.registrado_por.username])
        return respuesta
    return render(request, "reportes/historial.html", {"prestamos": prestamos, "desde": desde, "hasta": hasta})


def _sin_formula(texto):
    """Evita inyección de fórmulas al abrir el CSV en Excel (OWASP: CSV injection)."""
    return "'" + texto if texto[:1] in ("=", "+", "-", "@") else texto
