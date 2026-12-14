from django.contrib import admin

from .models import Incidencia


@admin.register(Incidencia)
class IncidenciaAdmin(admin.ModelAdmin):
    list_display = ("id", "titulo", "estado", "fecha", "reportado_por")
    list_filter = ("estado",)
