from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from catalogo.models import Titulo
from usuarios.permisos import personal_requerido, socio_requerido
from usuarios.servicios import ReglaNegocioError

from . import servicios
from .forms import DevolucionForm, PrestamoForm
from .models import Multa, Notificacion, Prestamo, Reserva, Suspension


def _volver(request, defecto):
    """Redirige a la página anterior solo si es del mismo sitio (evita open redirect)."""
    from django.utils.http import url_has_allowed_host_and_scheme

    siguiente = request.POST.get("next", "")
    if siguiente and url_has_allowed_host_and_scheme(siguiente, {request.get_host()}, request.is_secure()):
        return redirect(siguiente)
    return redirect(defecto)


@personal_requerido
def prestamo_registrar(request):
    form = PrestamoForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            prestamo = servicios.registrar_prestamo(form.socio, form.ejemplar, request.user)
            messages.success(request, f"Préstamo registrado. Vence el {prestamo.fecha_vencimiento:%d-%m-%Y}.")
            return redirect("circulacion:prestamos")
        except ReglaNegocioError as error:
            messages.error(request, error.message)
    return render(request, "circulacion/prestamo_form.html", {"form": form})


@personal_requerido
def devolucion_registrar(request):
    form = DevolucionForm(request.POST or None)
    resultado = None
    if request.method == "POST" and form.is_valid():
        prestamo = Prestamo.objects.filter(ejemplar__codigo=form.cleaned_data["codigo"],
                                           fecha_devolucion__isnull=True).first()
        if prestamo is None:
            messages.error(request, "No hay un préstamo vigente para ese ejemplar.")
        else:
            try:
                prestamo, multa, suspension = servicios.registrar_devolucion(prestamo, request.user)
                resultado = {"prestamo": prestamo, "multa": multa, "suspension": suspension}
                messages.success(request, "Devolución registrada.")
                form = DevolucionForm()
            except ReglaNegocioError as error:
                messages.error(request, error.message)
    return render(request, "circulacion/devolucion_form.html", {"form": form, "resultado": resultado})


@personal_requerido
@require_POST
def prestamo_devolver(request, pk):
    prestamo = get_object_or_404(Prestamo, pk=pk)
    try:
        _, multa, _ = servicios.registrar_devolucion(prestamo, request.user)
        texto = "Devolución registrada."
        if multa:
            texto += f" Se generó una multa de ${multa.monto}."
        messages.success(request, texto)
    except ReglaNegocioError as error:
        messages.error(request, error.message)
    return _volver(request, "circulacion:prestamos")


@login_required
@require_POST
def prestamo_renovar(request, pk):
    prestamo = get_object_or_404(Prestamo, pk=pk)
    if not (request.user.es_personal or request.user.es_socio):
        raise PermissionDenied
    try:
        servicios.renovar_prestamo(prestamo, request.user)
        messages.success(request, f"Préstamo renovado hasta el {prestamo.fecha_vencimiento:%d-%m-%Y}.")
    except ReglaNegocioError as error:
        messages.error(request, error.message)
    defecto = "circulacion:prestamos" if request.user.es_personal else "usuarios:mi_cuenta"
    return _volver(request, defecto)


@personal_requerido
def prestamos_listado(request):
    filtro = request.GET.get("filtro", "vigentes")
    prestamos = Prestamo.objects.select_related("socio__usuario", "ejemplar__titulo")
    hoy = timezone.localdate()
    if filtro == "vigentes":
        prestamos = prestamos.filter(fecha_devolucion__isnull=True)
    elif filtro == "atrasados":
        prestamos = prestamos.filter(fecha_devolucion__isnull=True, fecha_vencimiento__lt=hoy)
    pagina = Paginator(prestamos, 20).get_page(request.GET.get("page"))
    return render(request, "circulacion/prestamos_listado.html", {"pagina": pagina, "filtro": filtro, "hoy": hoy})


# ---------------------------------------------------------------- reservas
@socio_requerido
@require_POST
def reserva_crear(request, titulo_pk):
    titulo = get_object_or_404(Titulo, pk=titulo_pk)
    socio = getattr(request.user, "socio", None)
    if socio is None:
        raise PermissionDenied
    try:
        servicios.crear_reserva(socio, titulo)
        messages.success(request, "Reserva registrada. Le avisaremos por correo cuando esté disponible.")
    except ReglaNegocioError as error:
        messages.error(request, error.message)
    return redirect("catalogo:titulo_detalle", pk=titulo.pk)


@login_required
@require_POST
def reserva_cancelar(request, pk):
    reserva = get_object_or_404(Reserva, pk=pk)
    # Control de acceso a nivel de objeto (OWASP A01): un socio solo ve/cancela las suyas.
    if request.user.es_socio and reserva.socio.usuario_id != request.user.pk:
        raise PermissionDenied
    if not (request.user.es_socio or request.user.es_personal):
        raise PermissionDenied
    try:
        servicios.cancelar_reserva(reserva, request.user)
        messages.success(request, "Reserva cancelada.")
    except ReglaNegocioError as error:
        messages.error(request, error.message)
    defecto = "circulacion:reservas" if request.user.es_personal else "usuarios:mi_cuenta"
    return _volver(request, defecto)


@personal_requerido
def reservas_listado(request):
    estado = request.GET.get("estado", "activas")
    reservas = Reserva.objects.select_related("socio__usuario", "titulo", "ejemplar_asignado")
    if estado == "activas":
        reservas = reservas.filter(estado__in=[Reserva.Estado.PENDIENTE, Reserva.Estado.LISTA])
    pagina = Paginator(reservas, 20).get_page(request.GET.get("page"))
    return render(request, "circulacion/reservas_listado.html", {"pagina": pagina, "estado": estado})


# --------------------------------------------------------------- sanciones
@personal_requerido
def sanciones_listado(request):
    return render(request, "circulacion/sanciones.html", {
        "multas": Multa.objects.filter(pagada=False).select_related("socio__usuario", "prestamo__ejemplar__titulo"),
        "suspensiones": Suspension.objects.filter(vigente=True).select_related("socio__usuario"),
        "hoy": timezone.localdate(),
    })


@personal_requerido
@require_POST
def multa_pagar(request, pk):
    multa = get_object_or_404(Multa, pk=pk)
    try:
        servicios.pagar_multa(multa, request.user)
        messages.success(request, f"Pago de ${multa.monto} registrado.")
    except ReglaNegocioError as error:
        messages.error(request, error.message)
    return _volver(request, "circulacion:sanciones")


@personal_requerido
@require_POST
def suspension_levantar(request, pk):
    suspension = get_object_or_404(Suspension, pk=pk)
    try:
        servicios.levantar_suspension(suspension, request.user)
        messages.success(request, "Suspensión levantada.")
    except ReglaNegocioError as error:
        messages.error(request, error.message)
    return _volver(request, "circulacion:sanciones")


@personal_requerido
def notificaciones_listado(request):
    pagina = Paginator(Notificacion.objects.select_related("socio__usuario"), 25).get_page(request.GET.get("page"))
    return render(request, "circulacion/notificaciones.html", {"pagina": pagina})


@personal_requerido
@require_POST
def ejecutar_tareas(request):
    """Ejecuta manualmente las tareas programadas (útil para la demostración)."""
    r = servicios.procesar_reservas_vencidas()
    a = servicios.enviar_recordatorios()
    b = servicios.enviar_avisos_atraso()
    c = servicios.cerrar_suspensiones_cumplidas()
    messages.info(request, f"Tareas ejecutadas: {r} reservas vencidas, {a} recordatorios, "
                           f"{b} avisos de atraso, {c} suspensiones cerradas.")
    return redirect("circulacion:notificaciones")
