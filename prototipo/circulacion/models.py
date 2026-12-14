from django.conf import settings
from django.db import models
from django.utils import timezone

from catalogo.models import Ejemplar, Titulo
from usuarios.models import Socio


class Prestamo(models.Model):
    socio = models.ForeignKey(Socio, on_delete=models.PROTECT, related_name="prestamos")
    ejemplar = models.ForeignKey(Ejemplar, on_delete=models.PROTECT, related_name="prestamos")
    fecha_prestamo = models.DateField(default=timezone.localdate)
    fecha_vencimiento = models.DateField()
    fecha_devolucion = models.DateField(null=True, blank=True)
    renovaciones = models.PositiveIntegerField(default=0)
    registrado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                       related_name="prestamos_registrados")
    recordatorio_enviado = models.BooleanField(default=False)
    aviso_atraso_enviado = models.BooleanField(default=False)

    class Meta:
        ordering = ["-fecha_prestamo", "-id"]
        verbose_name = "préstamo"

    def __str__(self):
        return f"{self.ejemplar.codigo} → {self.socio.rut}"

    @property
    def vigente(self):
        return self.fecha_devolucion is None

    def calcular_atraso(self, fecha=None):
        """Días de atraso a la fecha indicada (o a la devolución, si ya se devolvió)."""
        referencia = self.fecha_devolucion or fecha or timezone.localdate()
        return max((referencia - self.fecha_vencimiento).days, 0)

    @property
    def atrasado(self):
        return self.vigente and self.calcular_atraso() > 0


class Reserva(models.Model):
    class Estado(models.TextChoices):
        PENDIENTE = "PENDIENTE", "En espera"
        LISTA = "LISTA", "Lista para retiro"
        COMPLETADA = "COMPLETADA", "Retirada"
        CANCELADA = "CANCELADA", "Cancelada"
        VENCIDA = "VENCIDA", "Vencida"

    socio = models.ForeignKey(Socio, on_delete=models.PROTECT, related_name="reservas")
    titulo = models.ForeignKey(Titulo, on_delete=models.PROTECT, related_name="reservas")
    fecha_solicitud = models.DateTimeField(auto_now_add=True)
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.PENDIENTE)
    ejemplar_asignado = models.ForeignKey(Ejemplar, on_delete=models.PROTECT, null=True, blank=True,
                                          related_name="reservas_asignadas")
    fecha_limite_retiro = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["fecha_solicitud", "id"]  # orden de solicitud (RF-17)

    def __str__(self):
        return f"Reserva {self.titulo.nombre} · {self.socio.rut} ({self.estado})"


class Multa(models.Model):
    socio = models.ForeignKey(Socio, on_delete=models.PROTECT, related_name="multas")
    prestamo = models.OneToOneField(Prestamo, on_delete=models.PROTECT, related_name="multa")
    dias_atraso = models.PositiveIntegerField()
    monto = models.PositiveIntegerField()
    pagada = models.BooleanField(default=False)
    fecha_pago = models.DateField(null=True, blank=True)

    def __str__(self):
        return f"Multa ${self.monto} · {self.socio.rut}"


class Suspension(models.Model):
    socio = models.ForeignKey(Socio, on_delete=models.PROTECT, related_name="suspensiones")
    prestamo = models.OneToOneField(Prestamo, on_delete=models.PROTECT, related_name="suspension")
    dias = models.PositiveIntegerField()
    fecha_inicio = models.DateField()
    fecha_fin = models.DateField()
    vigente = models.BooleanField(default=True)

    class Meta:
        verbose_name = "suspensión"
        verbose_name_plural = "suspensiones"

    def __str__(self):
        return f"Suspensión {self.dias} días · {self.socio.rut}"


class Notificacion(models.Model):
    """Registro de los correos automáticos enviados a los socios (RF-21 a RF-24)."""

    class Tipo(models.TextChoices):
        RECORDATORIO = "RECORDATORIO", "Recordatorio de vencimiento"
        ATRASO = "ATRASO", "Aviso de atraso"
        RESERVA_LISTA = "RESERVA_LISTA", "Reserva disponible"
        RESERVA_VENCIDA = "RESERVA_VENCIDA", "Reserva vencida"

    socio = models.ForeignKey(Socio, on_delete=models.PROTECT, related_name="notificaciones")
    tipo = models.CharField(max_length=20, choices=Tipo.choices)
    asunto = models.CharField(max_length=200)
    cuerpo = models.TextField()
    fecha_envio = models.DateTimeField(auto_now_add=True)
    enviada = models.BooleanField(default=False)

    class Meta:
        ordering = ["-fecha_envio"]
        verbose_name = "notificación"
        verbose_name_plural = "notificaciones"
