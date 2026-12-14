from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from auditoria.servicios import registrar
from usuarios.permisos import personal_requerido
from usuarios.servicios import ReglaNegocioError

from .forms import BusquedaForm, EjemplarForm, EstadoEjemplarForm, TituloForm
from .models import Ejemplar, Titulo
from .servicios import buscar_titulos, cambiar_estado_ejemplar, eliminar_ejemplar, eliminar_titulo


def buscar(request):
    """RF-08: catálogo público (visitantes sin iniciar sesión)."""
    form = BusquedaForm(request.GET or None)
    titulos = Titulo.objects.none()
    if form.is_valid():
        titulos = buscar_titulos(**form.cleaned_data)
    elif not request.GET:
        titulos = Titulo.objects.all()
    titulos = titulos.annotate(
        n_disponibles=Count("ejemplares", filter=Q(ejemplares__estado=Ejemplar.Estado.DISPONIBLE)),
        n_ejemplares=Count("ejemplares", filter=~Q(ejemplares__estado=Ejemplar.Estado.BAJA)),
    )
    pagina = Paginator(titulos, 15).get_page(request.GET.get("page"))
    parametros = request.GET.copy()
    parametros.pop("page", None)
    return render(request, "catalogo/buscar.html", {
        "form": form, "pagina": pagina, "parametros": parametros.urlencode(),
    })


def titulo_detalle(request, pk):
    titulo = get_object_or_404(Titulo, pk=pk)
    ejemplares = titulo.ejemplares.all()
    if not (request.user.is_authenticated and request.user.es_personal):
        ejemplares = ejemplares.exclude(estado=Ejemplar.Estado.BAJA)
    contexto = {
        "titulo": titulo,
        "ejemplares": ejemplares,
        "hay_disponibles": titulo.disponibles().exists(),
        "estado_form": EstadoEjemplarForm(),
    }
    if request.user.is_authenticated and request.user.es_socio:
        socio = getattr(request.user, "socio", None)
        if socio:
            contexto["reserva_activa"] = socio.reservas_activas().filter(titulo=titulo).first()
    return render(request, "catalogo/titulo_detalle.html", contexto)


@personal_requerido
def titulo_crear(request):
    form = TituloForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        titulo = form.save()
        registrar(request.user, "CREAR", titulo, f"Título {titulo.isbn} creado")
        messages.success(request, "Título registrado. Ahora agregue sus ejemplares.")
        return redirect("catalogo:titulo_detalle", pk=titulo.pk)
    return render(request, "catalogo/titulo_form.html", {"form": form, "accion": "Registrar título"})


@personal_requerido
def titulo_editar(request, pk):
    titulo = get_object_or_404(Titulo, pk=pk)
    form = TituloForm(request.POST or None, instance=titulo)
    if request.method == "POST" and form.is_valid():
        form.save()
        registrar(request.user, "MODIFICAR", titulo, f"Título {titulo.isbn} modificado")
        messages.success(request, "Título actualizado.")
        return redirect("catalogo:titulo_detalle", pk=titulo.pk)
    return render(request, "catalogo/titulo_form.html", {"form": form, "accion": "Editar título", "titulo": titulo})


@personal_requerido
@require_POST
def titulo_eliminar(request, pk):
    titulo = get_object_or_404(Titulo, pk=pk)
    try:
        eliminar_titulo(titulo, request.user)
        messages.success(request, "Título eliminado.")
        return redirect("catalogo:buscar")
    except ReglaNegocioError as error:
        messages.error(request, error.message)
        return redirect("catalogo:titulo_detalle", pk=pk)


@personal_requerido
def ejemplar_crear(request, pk):
    titulo = get_object_or_404(Titulo, pk=pk)
    form = EjemplarForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        ejemplar = form.save(commit=False)
        ejemplar.titulo = titulo
        ejemplar.save()
        registrar(request.user, "CREAR", ejemplar, f"Ejemplar {ejemplar.codigo} de {titulo.isbn}")
        messages.success(request, f"Ejemplar {ejemplar.codigo} agregado.")
        from circulacion.servicios import asignar_ejemplar_a_reserva

        asignar_ejemplar_a_reserva(ejemplar)
        return redirect("catalogo:titulo_detalle", pk=titulo.pk)
    return render(request, "catalogo/ejemplar_form.html", {"form": form, "titulo": titulo})


@personal_requerido
@require_POST
def ejemplar_estado(request, pk):
    ejemplar = get_object_or_404(Ejemplar, pk=pk)
    form = EstadoEjemplarForm(request.POST)
    if form.is_valid():
        try:
            cambiar_estado_ejemplar(ejemplar, form.cleaned_data["estado"], request.user)
            messages.success(request, "Estado del ejemplar actualizado.")
        except ReglaNegocioError as error:
            messages.error(request, error.message)
    else:
        messages.error(request, "Estado no válido.")
    return redirect("catalogo:titulo_detalle", pk=ejemplar.titulo_id)


@personal_requerido
@require_POST
def ejemplar_eliminar(request, pk):
    ejemplar = get_object_or_404(Ejemplar, pk=pk)
    titulo_id = ejemplar.titulo_id
    try:
        eliminar_ejemplar(ejemplar, request.user)
        messages.success(request, "Ejemplar eliminado.")
    except ReglaNegocioError as error:
        messages.error(request, error.message)
    return redirect("catalogo:titulo_detalle", pk=titulo_id)
