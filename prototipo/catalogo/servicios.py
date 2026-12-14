"""Reglas de negocio del catálogo (RF-07, RF-09, RF-10, RF-11)."""
from django.db import transaction
from django.db.models import Value
from django.db.models.functions import Replace

from auditoria.servicios import registrar
from usuarios.servicios import ReglaNegocioError

from .models import Ejemplar, Titulo

ESTADOS_OCUPADOS = [Ejemplar.Estado.PRESTADO, Ejemplar.Estado.RESERVADO]


def buscar_titulos(q="", autor="", categoria="", isbn=""):
    """RF-08: búsqueda pública. Usa el ORM (consultas parametrizadas, sin SQL manual)."""
    titulos = Titulo.objects.all()
    if q:
        titulos = titulos.filter(nombre__icontains=q)
    if autor:
        titulos = titulos.filter(autor__icontains=autor)
    if categoria:
        titulos = titulos.filter(categoria__icontains=categoria)
    if isbn:
        # Se compara sin guiones para que "9780132350884" encuentre "978-0-13-235088-4"
        limpio = isbn.replace("-", "").replace(" ", "")
        titulos = titulos.annotate(isbn_limpio=Replace("isbn", Value("-"), Value(""))).filter(
            isbn_limpio__icontains=limpio)
    return titulos


@transaction.atomic
def eliminar_titulo(titulo, funcionario):
    if titulo.ejemplares.filter(estado__in=ESTADOS_OCUPADOS).exists():
        raise ReglaNegocioError("No se puede eliminar: el título tiene ejemplares prestados o reservados.")
    if titulo.ejemplares.filter(prestamos__isnull=False).exists() or titulo.ejemplares.filter(
            estado__in=[Ejemplar.Estado.EXTRAVIADO, Ejemplar.Estado.BAJA]).exists():
        raise ReglaNegocioError(
            "No se puede eliminar: el título tiene historial de préstamos o ejemplares extraviados/dados de baja "
            "que deben conservarse. Dé de baja sus ejemplares en su lugar."
        )
    if titulo.reservas.exists():
        raise ReglaNegocioError("No se puede eliminar: el título tiene reservas registradas.")
    descripcion = f"Título {titulo.isbn} eliminado"
    registrar(funcionario, "ELIMINAR", titulo, descripcion)
    titulo.ejemplares.all().delete()
    titulo.delete()


@transaction.atomic
def eliminar_ejemplar(ejemplar, funcionario):
    if ejemplar.estado in ESTADOS_OCUPADOS:
        raise ReglaNegocioError("No se puede eliminar un ejemplar prestado o reservado.")
    if ejemplar.estado in (Ejemplar.Estado.EXTRAVIADO, Ejemplar.Estado.BAJA) or ejemplar.prestamos.exists():
        raise ReglaNegocioError("El ejemplar tiene historial y debe conservarse. Cambie su estado a 'Dado de baja'.")
    registrar(funcionario, "ELIMINAR", ejemplar, f"Ejemplar {ejemplar.codigo} eliminado")
    ejemplar.delete()


@transaction.atomic
def cambiar_estado_ejemplar(ejemplar, nuevo_estado, funcionario):
    if nuevo_estado not in Ejemplar.ESTADOS_MANUALES:
        raise ReglaNegocioError("Estado no permitido.")
    if ejemplar.estado in ESTADOS_OCUPADOS:
        raise ReglaNegocioError("El ejemplar está prestado o reservado; su estado lo controla la circulación.")
    anterior = ejemplar.estado
    ejemplar.estado = nuevo_estado
    ejemplar.save(update_fields=["estado"])
    registrar(funcionario, "CAMBIAR_ESTADO", ejemplar, f"{ejemplar.codigo}: {anterior} -> {nuevo_estado}")
    if nuevo_estado == Ejemplar.Estado.DISPONIBLE:
        # Si hay socios esperando el título, el ejemplar pasa a la cola de reservas (RF-17)
        from circulacion.servicios import asignar_ejemplar_a_reserva

        asignar_ejemplar_a_reserva(ejemplar)
    return ejemplar
