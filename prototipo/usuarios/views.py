from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST

from auditoria.servicios import registrar

from .forms import LoginForm, ParametrosForm, PersonalForm, SocioForm, SolicitudRegistroForm
from .models import ParametrosSistema, Socio, Usuario
from .permisos import administrador_requerido, personal_requerido
from .servicios import ReglaNegocioError, actualizar_socio, aprobar_socio, crear_socio, dar_de_baja_socio


class Login(auth_views.LoginView):
    template_name = "usuarios/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True


class RecuperarPassword(auth_views.PasswordResetView):
    """RF-05: envía un enlace de un solo uso al correo registrado."""

    template_name = "usuarios/password_reset.html"
    email_template_name = "usuarios/password_reset_email.txt"
    subject_template_name = "usuarios/password_reset_asunto.txt"
    success_url = reverse_lazy("usuarios:password_reset_done")


class RecuperarPasswordConfirmar(auth_views.PasswordResetConfirmView):
    template_name = "usuarios/password_reset_confirm.html"
    success_url = reverse_lazy("usuarios:password_reset_complete")


def solicitar_registro(request):
    """RF-03: solicitud pública de registro como socio."""
    if request.user.is_authenticated:
        return redirect("inicio")
    form = SolicitudRegistroForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        crear_socio(form.cleaned_data, password=form.cleaned_data["password1"], activo=False)
        messages.success(request, "Solicitud enviada. Podrá iniciar sesión cuando un bibliotecario la apruebe.")
        return redirect("usuarios:login")
    return render(request, "usuarios/registro.html", {"form": form})


@login_required
def mi_cuenta(request):
    contexto = {}
    socio = getattr(request.user, "socio", None) if request.user.es_socio else None
    if socio:
        contexto.update({
            "socio": socio,
            "prestamos": socio.prestamos.select_related("ejemplar__titulo").order_by("-fecha_prestamo")[:20],
            "reservas": socio.reservas.select_related("titulo").order_by("-fecha_solicitud")[:20],
            "multas": socio.multas.order_by("-id")[:20],
            "suspension": socio.suspension_vigente(),
        })
    return render(request, "usuarios/mi_cuenta.html", contexto)


# ---------- Gestión de socios (bibliotecario) RF-02, RF-03, RF-04 ----------

@personal_requerido
def socios_listado(request):
    socios = Socio.objects.select_related("usuario")
    q = request.GET.get("q", "").strip()
    estado = request.GET.get("estado", "")
    if q:
        socios = socios.filter(
            Q(rut__icontains=q.replace(".", "")) | Q(usuario__first_name__icontains=q)
            | Q(usuario__last_name__icontains=q) | Q(usuario__email__icontains=q)
        )
    if estado in Socio.Estado.values:
        socios = socios.filter(estado=estado)
    pagina = Paginator(socios, 20).get_page(request.GET.get("page"))
    return render(request, "usuarios/socios_listado.html", {
        "pagina": pagina, "q": q, "estado": estado, "estados": Socio.Estado.choices,
        "pendientes": Socio.objects.filter(estado=Socio.Estado.PENDIENTE).count(),
    })


@personal_requerido
def socio_detalle(request, pk):
    socio = get_object_or_404(Socio.objects.select_related("usuario"), pk=pk)
    return render(request, "usuarios/socio_detalle.html", {
        "socio": socio,
        "prestamos": socio.prestamos.select_related("ejemplar__titulo").order_by("-fecha_prestamo")[:20],
        "reservas": socio.reservas_activas().select_related("titulo"),
        "multas": socio.multas.order_by("-id"),
        "suspensiones": socio.suspensiones.order_by("-fecha_inicio"),
    })


@personal_requerido
def socio_crear(request):
    form = SocioForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        socio = crear_socio(form.cleaned_data, activo=True, funcionario=request.user)
        messages.success(request, f"Socio {socio} registrado.")
        return redirect("usuarios:socio_detalle", pk=socio.pk)
    return render(request, "usuarios/socio_form.html", {"form": form, "titulo": "Registrar socio"})


@personal_requerido
def socio_editar(request, pk):
    socio = get_object_or_404(Socio, pk=pk)
    form = SocioForm(request.POST or None, socio=socio)
    if request.method == "POST" and form.is_valid():
        actualizar_socio(socio, form.cleaned_data, request.user)
        messages.success(request, "Datos del socio actualizados.")
        return redirect("usuarios:socio_detalle", pk=socio.pk)
    return render(request, "usuarios/socio_form.html", {"form": form, "titulo": "Editar socio", "socio": socio})


@personal_requerido
@require_POST
def socio_aprobar(request, pk):
    socio = get_object_or_404(Socio, pk=pk)
    try:
        aprobar_socio(socio, request.user)
        messages.success(request, f"Socio {socio} activado.")
    except ReglaNegocioError as error:
        messages.error(request, error.message)
    return redirect("usuarios:socio_detalle", pk=pk)


@personal_requerido
@require_POST
def socio_baja(request, pk):
    socio = get_object_or_404(Socio, pk=pk)
    try:
        dar_de_baja_socio(socio, request.user)
        messages.success(request, f"Socio {socio} dado de baja.")
    except ReglaNegocioError as error:
        messages.error(request, error.message)
    return redirect("usuarios:socio_detalle", pk=pk)


# ---------- Administración: personal y parámetros RF-06, RF-18 ----------

@administrador_requerido
def personal_listado(request):
    form = PersonalForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        usuario = Usuario(username=d["username"], email=d["email"], first_name=d["first_name"],
                          last_name=d["last_name"], rol=d["rol"], is_active=True)
        usuario.set_password(d["password"])
        usuario.save()
        registrar(request.user, "CREAR", usuario, f"Cuenta de personal {usuario.username} ({usuario.rol})")
        messages.success(request, f"Cuenta {usuario.username} creada.")
        return redirect("usuarios:personal")
    personal = Usuario.objects.filter(rol__in=[Usuario.Rol.BIBLIOTECARIO, Usuario.Rol.ADMINISTRADOR]).order_by("username")
    return render(request, "usuarios/personal.html", {"form": form, "personal": personal})


@administrador_requerido
@require_POST
def personal_cambiar_estado(request, pk):
    usuario = get_object_or_404(Usuario, pk=pk, rol__in=[Usuario.Rol.BIBLIOTECARIO, Usuario.Rol.ADMINISTRADOR])
    if usuario == request.user:
        messages.error(request, "No puede desactivar su propia cuenta.")
        return redirect("usuarios:personal")
    usuario.is_active = not usuario.is_active
    usuario.save(update_fields=["is_active"])
    accion = "ACTIVAR" if usuario.is_active else "DESACTIVAR"
    registrar(request.user, accion, usuario, f"Cuenta de personal {usuario.username}")
    messages.success(request, f"Cuenta {usuario.username} {'activada' if usuario.is_active else 'desactivada'}.")
    return redirect("usuarios:personal")


@administrador_requerido
def parametros(request):
    instancia = ParametrosSistema.obtener()
    form = ParametrosForm(request.POST or None, instance=instancia)
    if request.method == "POST" and form.is_valid():
        form.save()
        registrar(request.user, "MODIFICAR", instancia, "Parámetros del sistema actualizados")
        messages.success(request, "Parámetros actualizados.")
        return redirect("usuarios:parametros")
    return render(request, "usuarios/parametros.html", {"form": form})
