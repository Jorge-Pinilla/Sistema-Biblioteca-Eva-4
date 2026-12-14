from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import ParametrosSistema, Socio, Usuario


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    list_display = ("username", "email", "first_name", "last_name", "rol", "is_active")
    list_filter = ("rol", "is_active")
    fieldsets = UserAdmin.fieldsets + (("Biblioteca", {"fields": ("rol", "telefono")}),)


@admin.register(Socio)
class SocioAdmin(admin.ModelAdmin):
    list_display = ("rut", "usuario", "estado", "fecha_registro")
    list_filter = ("estado",)
    search_fields = ("rut", "usuario__first_name", "usuario__last_name", "usuario__email")


admin.site.register(ParametrosSistema)
