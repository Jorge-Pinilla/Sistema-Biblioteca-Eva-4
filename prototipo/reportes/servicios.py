"""Consultas de reportes y estadísticas (RF-25 a RF-28)."""
from django.db.models import Count, Q
from django.utils import timezone

from catalogo.models import Titulo
from circulacion.models import Prestamo
from usuarios.models import Socio


def libros_mas_prestados(desde, hasta, limite=10):
    """RF-25"""
    filtro = Q(ejemplares__prestamos__fecha_prestamo__range=(desde, hasta))
    return (Titulo.objects.annotate(total=Count("ejemplares__prestamos", filter=filtro))
            .filter(total__gt=0).order_by("-total", "nombre")[:limite])


def socios_con_prestamos_vigentes():
    """RF-26: socios con préstamos vigentes, indicando cuántos están atrasados."""
    hoy = timezone.localdate()
    vigente = Q(prestamos__fecha_devolucion__isnull=True)
    return (Socio.objects.select_related("usuario")
            .annotate(vigentes=Count("prestamos", filter=vigente),
                      atrasados=Count("prestamos", filter=vigente & Q(prestamos__fecha_vencimiento__lt=hoy)))
            .filter(vigentes__gt=0).order_by("-atrasados", "-vigentes"))


def historial_prestamos(desde, hasta):
    """RF-27"""
    return (Prestamo.objects.filter(fecha_prestamo__range=(desde, hasta))
            .select_related("socio__usuario", "ejemplar__titulo", "registrado_por"))


def socios_mas_prestamos_concurrentes(limite=10):
    """RF-28: ranking por cantidad de préstamos vigentes simultáneos."""
    return (Socio.objects.select_related("usuario")
            .annotate(concurrentes=Count("prestamos", filter=Q(prestamos__fecha_devolucion__isnull=True)))
            .filter(concurrentes__gt=0).order_by("-concurrentes")[:limite])
