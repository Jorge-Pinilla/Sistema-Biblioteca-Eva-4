from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone

from .validadores import validador_rut, validador_telefono


class Usuario(AbstractUser):
    """Usuario del sistema (clase abstracta Usuario del diagrama de clases)."""

    class Rol(models.TextChoices):
        SOCIO = "SOCIO", "Socio"
        BIBLIOTECARIO = "BIBLIOTECARIO", "Bibliotecario"
        ADMINISTRADOR = "ADMINISTRADOR", "Administrador"

    rol = models.CharField(max_length=20, choices=Rol.choices, default=Rol.SOCIO)
    email = models.EmailField("correo", unique=True)
    telefono = models.CharField(max_length=20, blank=True, validators=[validador_telefono])

    @property
    def es_socio(self):
        return self.rol == self.Rol.SOCIO and not self.is_superuser

    @property
    def es_personal(self):
        """Bibliotecario o administrador (el administrador hereda sus permisos)."""
        return self.rol in (self.Rol.BIBLIOTECARIO, self.Rol.ADMINISTRADOR) or self.is_superuser

    @property
    def es_administrador(self):
        return self.rol == self.Rol.ADMINISTRADOR or self.is_superuser

    def __str__(self):
        return self.get_full_name() or self.username


class Socio(models.Model):
    class Estado(models.TextChoices):
        PENDIENTE = "PENDIENTE", "Pendiente de aprobación"
        ACTIVO = "ACTIVO", "Activo"
        BAJA = "BAJA", "Dado de baja"

    usuario = models.OneToOneField(Usuario, on_delete=models.PROTECT, related_name="socio")
    rut = models.CharField(max_length=12, unique=True, validators=[validador_rut])
    fecha_nacimiento = models.DateField(null=True, blank=True)
    direccion = models.CharField(max_length=200, blank=True)
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.PENDIENTE)
    fecha_registro = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["usuario__last_name", "usuario__first_name"]

    def __str__(self):
        return f"{self.usuario.get_full_name()} ({self.rut})"

    @property
    def rut_enmascarado(self):
        """Muestra solo los últimos dígitos (protección de datos personales, RNF-10)."""
        return "*" * max(len(self.rut) - 5, 0) + self.rut[-5:]

    # --- Consultas usadas por las reglas de negocio ---
    def prestamos_vigentes(self):
        return self.prestamos.filter(fecha_devolucion__isnull=True)

    def reservas_activas(self):
        from circulacion.models import Reserva

        return self.reservas.filter(estado__in=[Reserva.Estado.PENDIENTE, Reserva.Estado.LISTA])

    def multas_pendientes(self):
        return self.multas.filter(pagada=False)

    def suspension_vigente(self, hoy=None):
        hoy = hoy or timezone.localdate()
        return self.suspensiones.filter(vigente=True, fecha_fin__gte=hoy).first()


class ParametrosSistema(models.Model):
    """Parámetros de las reglas de negocio (RF-18). Registro único."""

    plazo_prestamo_dias = models.PositiveIntegerField(default=14)
    limite_prestamos = models.PositiveIntegerField(default=3)
    max_renovaciones = models.PositiveIntegerField(default=2)
    plazo_retiro_reserva_dias = models.PositiveIntegerField(default=3)
    multa_por_dia = models.PositiveIntegerField("multa por día de atraso (CLP)", default=500)
    suspension_por_dia = models.PositiveIntegerField("días de suspensión por día de atraso", default=1)
    dias_aviso_vencimiento = models.PositiveIntegerField("días de anticipación del recordatorio", default=2)

    class Meta:
        verbose_name = "parámetros del sistema"
        verbose_name_plural = "parámetros del sistema"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        pass  # no se permite eliminar la configuración

    @classmethod
    def obtener(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def __str__(self):
        return "Parámetros del sistema"
