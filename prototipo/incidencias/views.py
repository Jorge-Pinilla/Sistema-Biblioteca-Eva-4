from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from usuarios.permisos import personal_requerido

from .models import Incidencia


class IncidenciaForm(forms.ModelForm):
    class Meta:
        model = Incidencia
        fields = ["titulo", "descripcion", "pagina"]
        widgets = {"descripcion": forms.Textarea(attrs={"rows": 5})}

    def clean_titulo(self):
        titulo = self.cleaned_data["titulo"].strip()
        if len(titulo) < 5:
            raise forms.ValidationError("Describa el problema en al menos 5 caracteres.")
        return titulo


class SeguimientoForm(forms.Form):
    estado = forms.ChoiceField(choices=Incidencia.Estado.choices)
    nota = forms.CharField(widget=forms.Textarea(attrs={"rows": 3}), max_length=1000)


@login_required
def reportar(request):
    form = IncidenciaForm(request.POST or None, initial={"pagina": request.GET.get("pagina", "")[:200]})
    if request.method == "POST" and form.is_valid():
        incidencia = form.save(commit=False)
        incidencia.reportado_por = request.user
        incidencia.save()
        messages.success(request, f"Gracias. El error quedó registrado con el número #{incidencia.pk}.")
        return redirect("inicio")
    return render(request, "incidencias/reportar.html", {"form": form})


@personal_requerido
def listado(request):
    incidencias = Incidencia.objects.select_related("reportado_por")
    estado = request.GET.get("estado", "")
    if estado in Incidencia.Estado.values:
        incidencias = incidencias.filter(estado=estado)
    return render(request, "incidencias/listado.html", {
        "incidencias": incidencias, "estado": estado, "estados": Incidencia.Estado.choices})


@personal_requerido
def detalle(request, pk):
    incidencia = get_object_or_404(Incidencia, pk=pk)
    form = SeguimientoForm(request.POST or None, initial={"estado": incidencia.estado})
    if request.method == "POST" and form.is_valid():
        incidencia.estado = form.cleaned_data["estado"]
        marca = timezone.localtime().strftime("%d-%m-%Y %H:%M")
        incidencia.seguimiento += f"[{marca}] {request.user.username} ({incidencia.get_estado_display()}): {form.cleaned_data['nota']}\n"
        incidencia.save()
        messages.success(request, "Seguimiento registrado.")
        return redirect("incidencias:detalle", pk=pk)
    return render(request, "incidencias/detalle.html", {"incidencia": incidencia, "form": form})
