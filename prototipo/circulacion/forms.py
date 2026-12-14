from django import forms

from catalogo.models import Ejemplar
from usuarios.models import Socio
from usuarios.validadores import normalizar_rut, validador_rut


class PrestamoForm(forms.Form):
    """RNF-04: el préstamo se registra con solo dos datos (RUT y código)."""

    rut = forms.CharField(label="RUT del socio", max_length=12, validators=[validador_rut])
    codigo = forms.CharField(label="Código del ejemplar", max_length=30)

    def clean_rut(self):
        rut = normalizar_rut(self.cleaned_data["rut"].strip())
        try:
            self.socio = Socio.objects.select_related("usuario").get(rut=rut)
        except Socio.DoesNotExist:
            raise forms.ValidationError("No existe un socio con ese RUT.") from None
        return rut

    def clean_codigo(self):
        codigo = self.cleaned_data["codigo"].strip().upper()
        try:
            self.ejemplar = Ejemplar.objects.select_related("titulo").get(codigo=codigo)
        except Ejemplar.DoesNotExist:
            raise forms.ValidationError("No existe un ejemplar con ese código.") from None
        return codigo


class DevolucionForm(forms.Form):
    codigo = forms.CharField(label="Código del ejemplar", max_length=30)

    def clean_codigo(self):
        return self.cleaned_data["codigo"].strip().upper()
