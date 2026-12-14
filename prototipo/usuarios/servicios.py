"""Reglas de negocio del módulo de usuarios."""
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.crypto import get_random_string

from auditoria.servicios import registrar

from .models import Socio, Usuario


class ReglaNegocioError(ValidationError):
    """Error de una regla de negocio; su mensaje se muestra al usuario."""


@transaction.atomic
def crear_socio(datos, password=None, activo=False, funcionario=None):
    usuario = Usuario(
        username=datos["email"], email=datos["email"],
        first_name=datos["first_name"], last_name=datos["last_name"],
        telefono=datos["telefono"], rol=Usuario.Rol.SOCIO, is_active=activo,
    )
    # Si lo crea el bibliotecario se asigna una contraseña aleatoria y el socio
    # define la suya con "¿Olvidaste tu contraseña?" (RF-05).
    usuario.set_password(password or get_random_string(24))
    usuario.save()
    socio = Socio.objects.create(
        usuario=usuario, rut=datos["rut"],
        fecha_nacimiento=datos.get("fecha_nacimiento"), direccion=datos.get("direccion", ""),
        estado=Socio.Estado.ACTIVO if activo else Socio.Estado.PENDIENTE,
    )
    if funcionario:
        registrar(funcionario, "CREAR", socio, f"Socio {socio.rut} registrado por personal")
    return socio


@transaction.atomic
def actualizar_socio(socio, datos, funcionario):
    u = socio.usuario
    u.first_name, u.last_name = datos["first_name"], datos["last_name"]
    u.email = u.username = datos["email"]
    u.telefono = datos["telefono"]
    u.save()
    socio.rut = datos["rut"]
    socio.fecha_nacimiento = datos.get("fecha_nacimiento")
    socio.direccion = datos.get("direccion", "")
    socio.save()
    registrar(funcionario, "MODIFICAR", socio, f"Datos del socio {socio.rut} actualizados")
    return socio


@transaction.atomic
def aprobar_socio(socio, funcionario):
    """RF-03: el bibliotecario confirma la solicitud y la cuenta queda activa."""
    if socio.estado != Socio.Estado.PENDIENTE:
        raise ReglaNegocioError("La solicitud ya fue procesada.")
    socio.estado = Socio.Estado.ACTIVO
    socio.save(update_fields=["estado"])
    socio.usuario.is_active = True
    socio.usuario.save(update_fields=["is_active"])
    registrar(funcionario, "APROBAR", socio, f"Solicitud de socio {socio.rut} aprobada")
    return socio


@transaction.atomic
def dar_de_baja_socio(socio, funcionario):
    """RF-04: no se da de baja a socios con préstamos, reservas o multas pendientes."""
    motivos = []
    if socio.prestamos_vigentes().exists():
        motivos.append("préstamos vigentes")
    if socio.reservas_activas().exists():
        motivos.append("reservas activas")
    if socio.multas_pendientes().exists():
        motivos.append("multas pendientes")
    if motivos:
        raise ReglaNegocioError("No se puede dar de baja al socio porque tiene " + ", ".join(motivos) + ".")
    socio.estado = Socio.Estado.BAJA
    socio.save(update_fields=["estado"])
    socio.usuario.is_active = False
    socio.usuario.save(update_fields=["is_active"])
    registrar(funcionario, "BAJA", socio, f"Socio {socio.rut} dado de baja")
    return socio
