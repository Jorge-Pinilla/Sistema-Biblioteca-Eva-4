"""
Tareas programadas (componente "Tareas programadas" del diagrama de arquitectura).

Se ejecuta una vez al día con cron (Linux) o el Programador de tareas (Windows):
    python manage.py procesar_tareas
"""
from django.core.management.base import BaseCommand

from circulacion import servicios


class Command(BaseCommand):
    help = "Procesa reservas vencidas, recordatorios, avisos de atraso y suspensiones cumplidas."

    def handle(self, *args, **opciones):
        r = servicios.procesar_reservas_vencidas()
        a = servicios.enviar_recordatorios()
        b = servicios.enviar_avisos_atraso()
        c = servicios.cerrar_suspensiones_cumplidas()
        self.stdout.write(self.style.SUCCESS(
            f"Reservas vencidas: {r} | Recordatorios: {a} | Avisos de atraso: {b} | Suspensiones cerradas: {c}"
        ))
