from django import forms

from .models import Ejemplar, Titulo
from .validadores import validar_autor_libro, validar_titulo_libro


class TituloForm(forms.ModelForm):
    class Meta:
        model = Titulo
        fields = ["isbn", "nombre", "autor", "categoria", "editorial", "anio", "valor"]

    def clean_isbn(self):
        return self.cleaned_data["isbn"].strip()

    def clean_nombre(self):
        valor, mensaje = validar_titulo_libro(self.cleaned_data["nombre"])
        if valor is None:
            raise forms.ValidationError(mensaje)
        return valor

    def clean_autor(self):
        valor, mensaje = validar_autor_libro(self.cleaned_data["autor"])
        if valor is None:
            raise forms.ValidationError(mensaje)
        return valor

    def clean_anio(self):
        anio = self.cleaned_data.get("anio")
        if anio is not None and not (1450 <= anio <= 2100):
            raise forms.ValidationError("Año fuera de rango.")
        return anio


class EjemplarForm(forms.ModelForm):
    class Meta:
        model = Ejemplar
        fields = ["codigo", "ubicacion"]

    def clean_codigo(self):
        return self.cleaned_data["codigo"].strip().upper()


class EstadoEjemplarForm(forms.Form):
    estado = forms.ChoiceField(choices=[(e.value, e.label) for e in Ejemplar.ESTADOS_MANUALES])


class BusquedaForm(forms.Form):
    """RF-08: filtros de búsqueda del catálogo."""

    q = forms.CharField(label="Título", required=False, max_length=100)
    autor = forms.CharField(required=False, max_length=100)
    categoria = forms.CharField(label="Categoría", required=False, max_length=100)
    isbn = forms.CharField(label="ISBN", required=False, max_length=50)
