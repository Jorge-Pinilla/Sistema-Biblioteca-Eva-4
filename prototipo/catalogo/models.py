from django.core.validators import MinValueValidator
from django.db import models

from .validadores import validador_isbn


class Titulo(models.Model):
    isbn = models.CharField("ISBN", max_length=50, unique=True, validators=[validador_isbn])
    nombre = models.CharField("título", max_length=255, db_index=True)
    autor = models.CharField(max_length=200, db_index=True)
    categoria = models.CharField("categoría", max_length=100, db_index=True)
    editorial = models.CharField(max_length=150, blank=True)
    anio = models.PositiveIntegerField("año", null=True, blank=True)
    valor = models.DecimalField("valor de reposición", max_digits=10, decimal_places=2,
                                default=0, validators=[MinValueValidator(0)])

    class Meta:
        ordering = ["nombre"]
        verbose_name = "título"

    def __str__(self):
        return f"{self.nombre} — {self.autor}"

    def disponibles(self):
        return self.ejemplares.filter(estado=Ejemplar.Estado.DISPONIBLE)


class Ejemplar(models.Model):
    """RF-09 / RF-10: unidad física de un título con estado propio."""

    class Estado(models.TextChoices):
        DISPONIBLE = "DISPONIBLE", "Disponible"
        PRESTADO = "PRESTADO", "Prestado"
        RESERVADO = "RESERVADO", "Reservado"
        REPARACION = "REPARACION", "En reparación"
        EXTRAVIADO = "EXTRAVIADO", "Extraviado"
        BAJA = "BAJA", "Dado de baja"

    titulo = models.ForeignKey(Titulo, on_delete=models.PROTECT, related_name="ejemplares")
    codigo = models.CharField("código", max_length=30, unique=True)
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.DISPONIBLE)
    ubicacion = models.CharField("ubicación", max_length=60, blank=True)

    # Estados que el personal puede asignar manualmente (los demás los maneja la circulación)
    ESTADOS_MANUALES = [Estado.DISPONIBLE, Estado.REPARACION, Estado.EXTRAVIADO, Estado.BAJA]

    class Meta:
        ordering = ["titulo__nombre", "codigo"]
        verbose_name_plural = "ejemplares"

    def __str__(self):
        return f"{self.codigo} · {self.titulo.nombre}"
