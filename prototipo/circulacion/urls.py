from django.urls import path

from . import views

app_name = "circulacion"
urlpatterns = [
    path("prestamos/", views.prestamos_listado, name="prestamos"),
    path("prestamos/nuevo/", views.prestamo_registrar, name="prestamo_registrar"),
    path("prestamos/<int:pk>/devolver/", views.prestamo_devolver, name="prestamo_devolver"),
    path("prestamos/<int:pk>/renovar/", views.prestamo_renovar, name="prestamo_renovar"),
    path("devoluciones/", views.devolucion_registrar, name="devolucion"),
    path("reservas/", views.reservas_listado, name="reservas"),
    path("reservas/titulo/<int:titulo_pk>/", views.reserva_crear, name="reserva_crear"),
    path("reservas/<int:pk>/cancelar/", views.reserva_cancelar, name="reserva_cancelar"),
    path("sanciones/", views.sanciones_listado, name="sanciones"),
    path("multas/<int:pk>/pagar/", views.multa_pagar, name="multa_pagar"),
    path("suspensiones/<int:pk>/levantar/", views.suspension_levantar, name="suspension_levantar"),
    path("notificaciones/", views.notificaciones_listado, name="notificaciones"),
    path("tareas/ejecutar/", views.ejecutar_tareas, name="ejecutar_tareas"),
]
