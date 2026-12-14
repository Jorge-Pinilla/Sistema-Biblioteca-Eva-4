from django.conf import settings
from django.db import models


class Incidencia(models.Model):
    """RF-30: registro y seguimiento de errores (bugs) reportados."""

    class Estado(models.TextChoices):
        ABIERTA = "ABIERTA", "Abierta"
        EN_REVISION = "EN_REVISION", "En revisión"
        RESUELTA = "RESUELTA", "Resuelta"
        DESCARTADA = "DESCARTADA", "Descartada"

    titulo = models.CharField(max_length=150)
    descripcion = models.TextField(max_length=3000)
    pagina = models.CharField("página donde ocurrió", max_length=200, blank=True)
    fecha = models.DateTimeField(auto_now_add=True)
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.ABIERTA)
    reportado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                      null=True, blank=True, related_name="incidencias")
    seguimiento = models.TextField(blank=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-fecha"]

    def __str__(self):
        return f"#{self.pk} {self.titulo} ({self.get_estado_display()})"
