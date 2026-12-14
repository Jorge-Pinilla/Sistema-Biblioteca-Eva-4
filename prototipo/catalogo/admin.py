from django.contrib import admin

from .models import Ejemplar, Titulo


class EjemplarInline(admin.TabularInline):
    model = Ejemplar
    extra = 0


@admin.register(Titulo)
class TituloAdmin(admin.ModelAdmin):
    list_display = ("isbn", "nombre", "autor", "categoria")
    search_fields = ("isbn", "nombre", "autor", "categoria")
    inlines = [EjemplarInline]


@admin.register(Ejemplar)
class EjemplarAdmin(admin.ModelAdmin):
    list_display = ("codigo", "titulo", "estado")
    list_filter = ("estado",)
    search_fields = ("codigo", "titulo__nombre")
