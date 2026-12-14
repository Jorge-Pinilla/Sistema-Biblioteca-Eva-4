"""
Reglas de negocio de circulación: préstamos, devoluciones, renovaciones,
reservas, sanciones y notificaciones (RF-12 a RF-24).

Toda la lógica vive aquí (y no en las vistas) para poder probarla con pruebas
unitarias y reutilizarla desde las tareas programadas.
"""
import logging
from datetime import timedelta

from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from auditoria.servicios import registrar
from catalogo.models import Ejemplar
from usuarios.models import ParametrosSistema, Socio
from usuarios.servicios import ReglaNegocioError

from .models import Multa, Notificacion, Prestamo, Reserva, Suspension

logger = logging.getLogger("seguridad")


def _hoy(hoy=None):
    return hoy or timezone.localdate()


# ------------------------------------------------------------------ correo
def notificar(socio, tipo, asunto, cuerpo):
    """Envía un correo desde la cuenta institucional (RF-21) y deja registro."""
    notificacion = Notificacion.objects.create(socio=socio, tipo=tipo, asunto=asunto, cuerpo=cuerpo)
    try:
        send_mail(asunto, cuerpo, None, [socio.usuario.email], fail_silently=False)
        notificacion.enviada = True
        notificacion.save(update_fields=["enviada"])
    except Exception:  # el fallo del correo no debe revertir la operación
        logger.exception("No se pudo enviar la notificación %s", notificacion.pk)
    return notificacion


# --------------------------------------------------------------- préstamos
def verificar_puede_prestar(socio, hoy=None):
    """RF-12: socio activo, sin multas, sin suspensión y bajo el límite."""
    hoy = _hoy(hoy)
    parametros = ParametrosSistema.obtener()
    if socio.estado != Socio.Estado.ACTIVO:
        raise ReglaNegocioError("El socio no está activo.")
    if socio.multas_pendientes().exists():
        raise ReglaNegocioError("El socio tiene multas pendientes de pago.")
    suspension = socio.suspension_vigente(hoy)
    if suspension:
        raise ReglaNegocioError(f"El socio está suspendido hasta el {suspension.fecha_fin:%d-%m-%Y}.")
    if socio.prestamos_vigentes().count() >= parametros.limite_prestamos:
        raise ReglaNegocioError(f"El socio alcanzó el límite de {parametros.limite_prestamos} préstamos simultáneos.")


@transaction.atomic
def registrar_prestamo(socio, ejemplar, funcionario, hoy=None):
    hoy = _hoy(hoy)
    ejemplar = Ejemplar.objects.select_for_update().get(pk=ejemplar.pk)
    verificar_puede_prestar(socio, hoy)

    reserva = None
    if ejemplar.estado == Ejemplar.Estado.RESERVADO:
        reserva = Reserva.objects.filter(ejemplar_asignado=ejemplar, estado=Reserva.Estado.LISTA).first()
        if reserva is None or reserva.socio_id != socio.pk:
            raise ReglaNegocioError("El ejemplar está reservado para otro socio.")
    elif ejemplar.estado != Ejemplar.Estado.DISPONIBLE:
        raise ReglaNegocioError(f"El ejemplar no está disponible (estado: {ejemplar.get_estado_display()}).")

    parametros = ParametrosSistema.obtener()
    prestamo = Prestamo.objects.create(
        socio=socio, ejemplar=ejemplar, fecha_prestamo=hoy,
        fecha_vencimiento=hoy + timedelta(days=parametros.plazo_prestamo_dias),
        registrado_por=funcionario,
    )
    ejemplar.estado = Ejemplar.Estado.PRESTADO
    ejemplar.save(update_fields=["estado"])

    # La reserva del socio para este título queda cumplida.
    if reserva is None:
        reserva = socio.reservas.filter(titulo=ejemplar.titulo, estado=Reserva.Estado.PENDIENTE).first()
    if reserva:
        reserva.estado = Reserva.Estado.COMPLETADA
        reserva.save(update_fields=["estado"])

    registrar(funcionario, "PRESTAMO", prestamo,
              f"Ejemplar {ejemplar.codigo} a socio {socio.rut}, vence {prestamo.fecha_vencimiento:%d-%m-%Y}")
    return prestamo


@transaction.atomic
def registrar_devolucion(prestamo, funcionario, hoy=None):
    """RF-13 y RF-19: libera el ejemplar y calcula multa/suspensión si hay atraso."""
    hoy = _hoy(hoy)
    prestamo = Prestamo.objects.select_for_update().get(pk=prestamo.pk)
    if not prestamo.vigente:
        raise ReglaNegocioError("Este préstamo ya fue devuelto.")

    prestamo.fecha_devolucion = hoy
    prestamo.save(update_fields=["fecha_devolucion"])
    dias_atraso = prestamo.calcular_atraso()
    parametros = ParametrosSistema.obtener()

    multa = suspension = None
    if dias_atraso > 0:
        monto = dias_atraso * parametros.multa_por_dia
        if monto > 0:
            multa = Multa.objects.create(socio=prestamo.socio, prestamo=prestamo,
                                         dias_atraso=dias_atraso, monto=monto)
        dias_suspension = dias_atraso * parametros.suspension_por_dia
        if dias_suspension > 0:
            suspension = Suspension.objects.create(
                socio=prestamo.socio, prestamo=prestamo, dias=dias_suspension,
                fecha_inicio=hoy, fecha_fin=hoy + timedelta(days=dias_suspension - 1),
            )

    ejemplar = prestamo.ejemplar
    ejemplar.estado = Ejemplar.Estado.DISPONIBLE
    ejemplar.save(update_fields=["estado"])
    asignar_ejemplar_a_reserva(ejemplar, hoy)  # RF-17

    detalle = f"Ejemplar {ejemplar.codigo} devuelto"
    if dias_atraso:
        detalle += f" con {dias_atraso} día(s) de atraso"
    registrar(funcionario, "DEVOLUCION", prestamo, detalle)
    return prestamo, multa, suspension


@transaction.atomic
def renovar_prestamo(prestamo, usuario, hoy=None):
    """RF-14: extiende el plazo si no hay reservas de otros socios ni se supera el máximo."""
    hoy = _hoy(hoy)
    parametros = ParametrosSistema.obtener()
    if usuario.es_socio and prestamo.socio.usuario_id != usuario.pk:
        raise ReglaNegocioError("Solo puede renovar sus propios préstamos.")
    if not prestamo.vigente:
        raise ReglaNegocioError("El préstamo ya fue devuelto.")
    if prestamo.calcular_atraso(hoy) > 0:
        raise ReglaNegocioError("No se puede renovar un préstamo atrasado; debe devolverse.")
    if prestamo.renovaciones >= parametros.max_renovaciones:
        raise ReglaNegocioError(f"Se alcanzó el máximo de {parametros.max_renovaciones} renovaciones.")
    if Reserva.objects.filter(titulo=prestamo.ejemplar.titulo, estado=Reserva.Estado.PENDIENTE).exclude(
            socio=prestamo.socio).exists():
        raise ReglaNegocioError("No se puede renovar: otros socios tienen reservas pendientes de este título.")

    prestamo.fecha_vencimiento += timedelta(days=parametros.plazo_prestamo_dias)
    prestamo.renovaciones += 1
    prestamo.recordatorio_enviado = False
    prestamo.save(update_fields=["fecha_vencimiento", "renovaciones", "recordatorio_enviado"])
    registrar(usuario, "RENOVACION", prestamo,
              f"Renovación {prestamo.renovaciones}, nuevo vencimiento {prestamo.fecha_vencimiento:%d-%m-%Y}")
    return prestamo


# ---------------------------------------------------------------- reservas
@transaction.atomic
def crear_reserva(socio, titulo, hoy=None):
    """RF-15: el socio reserva un título que está prestado."""
    if socio.estado != Socio.Estado.ACTIVO:
        raise ReglaNegocioError("Solo los socios activos pueden reservar.")
    if socio.reservas_activas().filter(titulo=titulo).exists():
        raise ReglaNegocioError("Ya tiene una reserva activa para este título.")
    if socio.prestamos_vigentes().filter(ejemplar__titulo=titulo).exists():
        raise ReglaNegocioError("Ya tiene este título en préstamo.")
    if titulo.disponibles().exists():
        raise ReglaNegocioError("Hay ejemplares disponibles: puede solicitarlo directamente en el mesón.")
    en_circulacion = titulo.ejemplares.filter(estado__in=[
        Ejemplar.Estado.PRESTADO, Ejemplar.Estado.RESERVADO, Ejemplar.Estado.REPARACION])
    if not en_circulacion.exists():
        raise ReglaNegocioError("El título no tiene ejemplares en circulación para reservar.")
    reserva = Reserva.objects.create(socio=socio, titulo=titulo)
    registrar(socio.usuario, "RESERVA", reserva, f"Reserva de {titulo.isbn} por socio {socio.rut}")
    return reserva


@transaction.atomic
def asignar_ejemplar_a_reserva(ejemplar, hoy=None):
    """RF-17: al quedar libre un ejemplar se asigna al primer socio en la cola."""
    hoy = _hoy(hoy)
    ejemplar.refresh_from_db()
    if ejemplar.estado != Ejemplar.Estado.DISPONIBLE:
        return None
    reserva = (Reserva.objects
               .filter(titulo=ejemplar.titulo_id, estado=Reserva.Estado.PENDIENTE)
               .order_by("fecha_solicitud", "id").first())
    if reserva is None:
        return None
    parametros = ParametrosSistema.obtener()
    reserva.estado = Reserva.Estado.LISTA
    reserva.ejemplar_asignado = ejemplar
    reserva.fecha_limite_retiro = hoy + timedelta(days=parametros.plazo_retiro_reserva_dias)
    reserva.save(update_fields=["estado", "ejemplar_asignado", "fecha_limite_retiro"])
    ejemplar.estado = Ejemplar.Estado.RESERVADO
    ejemplar.save(update_fields=["estado"])
    notificar(  # RF-24
        reserva.socio, Notificacion.Tipo.RESERVA_LISTA,
        f"Su reserva de «{ejemplar.titulo.nombre}» está disponible",
        f"Estimado/a {reserva.socio.usuario.get_full_name()}:\n\n"
        f"El libro «{ejemplar.titulo.nombre}» que reservó está disponible para retiro "
        f"(ejemplar {ejemplar.codigo}). Plazo máximo de retiro: {reserva.fecha_limite_retiro:%d-%m-%Y}.\n\n"
        "Biblioteca Municipal del Conocimiento",
    )
    return reserva


@transaction.atomic
def cancelar_reserva(reserva, usuario, hoy=None):
    """RF-16: el socio (solo las suyas) o el bibliotecario cancelan una reserva."""
    if usuario.es_socio and reserva.socio.usuario_id != usuario.pk:
        raise ReglaNegocioError("No puede cancelar reservas de otros socios.")
    if reserva.estado not in (Reserva.Estado.PENDIENTE, Reserva.Estado.LISTA):
        raise ReglaNegocioError("La reserva ya no está activa.")
    ejemplar = reserva.ejemplar_asignado if reserva.estado == Reserva.Estado.LISTA else None
    reserva.estado = Reserva.Estado.CANCELADA
    reserva.save(update_fields=["estado"])
    if ejemplar:
        ejemplar.estado = Ejemplar.Estado.DISPONIBLE
        ejemplar.save(update_fields=["estado"])
        asignar_ejemplar_a_reserva(ejemplar, hoy)
    registrar(usuario, "CANCELAR_RESERVA", reserva, f"Reserva de {reserva.titulo.isbn} cancelada")
    return reserva


# --------------------------------------------------------------- sanciones
@transaction.atomic
def pagar_multa(multa, funcionario, hoy=None):
    """RF-20: registrar el pago de una multa."""
    if multa.pagada:
        raise ReglaNegocioError("La multa ya está pagada.")
    multa.pagada = True
    multa.fecha_pago = _hoy(hoy)
    multa.save(update_fields=["pagada", "fecha_pago"])
    registrar(funcionario, "PAGO_MULTA", multa, f"Pago de ${multa.monto} del socio {multa.socio.rut}")
    return multa


@transaction.atomic
def levantar_suspension(suspension, funcionario):
    """RF-20: levantar una suspensión cumplida o regularizada."""
    if not suspension.vigente:
        raise ReglaNegocioError("La suspensión ya no está vigente.")
    suspension.vigente = False
    suspension.save(update_fields=["vigente"])
    registrar(funcionario, "LEVANTAR_SUSPENSION", suspension, f"Suspensión del socio {suspension.socio.rut}")
    return suspension


# ------------------------------------------------------ tareas programadas
def procesar_reservas_vencidas(hoy=None):
    """RF-17: anula reservas no retiradas a tiempo y pasa el ejemplar al siguiente."""
    hoy = _hoy(hoy)
    total = 0
    vencidas = Reserva.objects.filter(estado=Reserva.Estado.LISTA, fecha_limite_retiro__lt=hoy)
    for reserva in vencidas.select_related("ejemplar_asignado", "titulo", "socio__usuario"):
        with transaction.atomic():
            ejemplar = reserva.ejemplar_asignado
            reserva.estado = Reserva.Estado.VENCIDA
            reserva.save(update_fields=["estado"])
            notificar(reserva.socio, Notificacion.Tipo.RESERVA_VENCIDA,
                      f"Su reserva de «{reserva.titulo.nombre}» venció",
                      "El plazo de retiro terminó y la reserva fue anulada.")
            if ejemplar:
                ejemplar.estado = Ejemplar.Estado.DISPONIBLE
                ejemplar.save(update_fields=["estado"])
                asignar_ejemplar_a_reserva(ejemplar, hoy)
            registrar(None, "VENCER_RESERVA", reserva, "Reserva anulada por plazo de retiro vencido")
            total += 1
    return total


def enviar_recordatorios(hoy=None):
    """RF-22: recordatorio antes del vencimiento del préstamo."""
    hoy = _hoy(hoy)
    dias = ParametrosSistema.obtener().dias_aviso_vencimiento
    prestamos = Prestamo.objects.filter(
        fecha_devolucion__isnull=True, recordatorio_enviado=False,
        fecha_vencimiento__gte=hoy, fecha_vencimiento__lte=hoy + timedelta(days=dias),
    ).select_related("socio__usuario", "ejemplar__titulo")
    total = 0
    for p in prestamos:
        notificar(p.socio, Notificacion.Tipo.RECORDATORIO,
                  f"Recordatorio: «{p.ejemplar.titulo.nombre}» vence el {p.fecha_vencimiento:%d-%m-%Y}",
                  f"Le recordamos devolver o renovar el libro «{p.ejemplar.titulo.nombre}» "
                  f"antes del {p.fecha_vencimiento:%d-%m-%Y}.")
        p.recordatorio_enviado = True
        p.save(update_fields=["recordatorio_enviado"])
        total += 1
    return total


def enviar_avisos_atraso(hoy=None):
    """RF-23: aviso de atraso con días y sanción asociada."""
    hoy = _hoy(hoy)
    parametros = ParametrosSistema.obtener()
    prestamos = Prestamo.objects.filter(
        fecha_devolucion__isnull=True, aviso_atraso_enviado=False, fecha_vencimiento__lt=hoy,
    ).select_related("socio__usuario", "ejemplar__titulo")
    total = 0
    for p in prestamos:
        dias = p.calcular_atraso(hoy)
        notificar(p.socio, Notificacion.Tipo.ATRASO,
                  f"Préstamo atrasado: «{p.ejemplar.titulo.nombre}»",
                  f"Su préstamo tiene {dias} día(s) de atraso. Multa acumulada a la fecha: "
                  f"${dias * parametros.multa_por_dia} y {dias * parametros.suspension_por_dia} día(s) "
                  "de suspensión. La sanción aumenta por cada día adicional de atraso.")
        p.aviso_atraso_enviado = True
        p.save(update_fields=["aviso_atraso_enviado"])
        total += 1
    return total


def cerrar_suspensiones_cumplidas(hoy=None):
    hoy = _hoy(hoy)
    return Suspension.objects.filter(vigente=True, fecha_fin__lt=hoy).update(vigente=False)
