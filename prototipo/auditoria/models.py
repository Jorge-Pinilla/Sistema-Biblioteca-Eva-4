from django.conf import settings
from django.db import models


class RegistroAuditoria(models.Model):
    """RF-29: quién realizó cada operación y cuándo."""

    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                null=True, blank=True, related_name="acciones_auditadas")
    accion = models.CharField(max_length=40)
    entidad = models.CharField(max_length=40)
    entidad_id = models.CharField(max_length=40, blank=True)
    detalle = models.CharField(max_length=255, blank=True)
    fecha_hora = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-fecha_hora"]
        verbose_name = "registro de auditoría"
        verbose_name_plural = "registros de auditoría"

    def __str__(self):
        return f"{self.fecha_hora:%d-%m-%Y %H:%M} {self.usuario} {self.accion} {self.entidad}"
