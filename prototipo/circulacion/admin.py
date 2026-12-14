from django.contrib import admin

from .models import Multa, Notificacion, Prestamo, Reserva, Suspension


@admin.register(Prestamo)
class PrestamoAdmin(admin.ModelAdmin):
    list_display = ("ejemplar", "socio", "fecha_prestamo", "fecha_vencimiento", "fecha_devolucion", "renovaciones")
    list_filter = ("fecha_devolucion",)


@admin.register(Reserva)
class ReservaAdmin(admin.ModelAdmin):
    list_display = ("titulo", "socio", "fecha_solicitud", "estado", "fecha_limite_retiro")
    list_filter = ("estado",)


admin.site.register(Multa)
admin.site.register(Suspension)
admin.site.register(Notificacion)
