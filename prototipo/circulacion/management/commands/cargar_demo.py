"""
Carga datos de demostración para revisar el prototipo.

    python manage.py cargar_demo

Crea un administrador, un bibliotecario, socios, títulos y ejemplares.
Las contraseñas de demostración se muestran en consola; cámbielas en cualquier
ambiente que no sea local.
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from catalogo.models import Ejemplar, Titulo
from circulacion import servicios
from usuarios.models import ParametrosSistema, Socio, Usuario

PASSWORD_DEMO = "Biblioteca.2026"

TITULOS = [
    ("978-956-12-1234-5", "Cien años de soledad", "Gabriel García Márquez", "Novela", 3),
    ("978-84-376-0494-7", "Rayuela", "Julio Cortázar", "Novela", 2),
    ("978-956-262-000-1", "Veinte poemas de amor y una canción desesperada", "Pablo Neruda", "Poesía", 2),
    ("978-0-13-235088-4", "Clean Code", "Robert C. Martin", "Informática", 1),
    ("978-0-201-63361-0", "Design Patterns", "Erich Gamma", "Informática", 1),
    ("978-956-8601-01-2", "Historia de Chile", "Gabriel Salazar", "Historia", 2),
]

SOCIOS = [
    ("Juan", "Pérez", "12.345.678-5", "juan.perez@correo.cl", "+56 9 1111 2222", Socio.Estado.ACTIVO),
    ("María", "González", "11.111.111-1", "maria.gonzalez@correo.cl", "+56 9 3333 4444", Socio.Estado.ACTIVO),
    ("Pedro", "Soto", "22.222.222-2", "pedro.soto@correo.cl", "+56 9 5555 6666", Socio.Estado.PENDIENTE),
]


class Command(BaseCommand):
    help = "Carga datos de demostración del Sistema de Gestión de Biblioteca."

    @transaction.atomic
    def handle(self, *args, **opciones):
        ParametrosSistema.obtener()

        admin, _ = Usuario.objects.get_or_create(username="admin", defaults={
            "email": "admin@biblioteca.cl", "first_name": "Ana", "last_name": "Administradora",
            "rol": Usuario.Rol.ADMINISTRADOR, "is_staff": True, "is_superuser": True})
        admin.set_password(PASSWORD_DEMO)
        admin.save()

        biblio, _ = Usuario.objects.get_or_create(username="bibliotecario", defaults={
            "email": "bibliotecario@biblioteca.cl", "first_name": "Bruno", "last_name": "Bibliotecario",
            "rol": Usuario.Rol.BIBLIOTECARIO})
        biblio.set_password(PASSWORD_DEMO)
        biblio.save()

        socios = []
        for nombre, apellido, rut, email, fono, estado in SOCIOS:
            rut_n = rut.replace(".", "")
            socio = Socio.objects.filter(rut=rut_n).first()
            if not socio:
                u = Usuario(username=email, email=email, first_name=nombre, last_name=apellido,
                            telefono=fono, rol=Usuario.Rol.SOCIO, is_active=estado == Socio.Estado.ACTIVO)
                u.set_password(PASSWORD_DEMO)
                u.save()
                socio = Socio.objects.create(usuario=u, rut=rut_n, estado=estado)
            socios.append(socio)

        for isbn, nombre, autor, categoria, n in TITULOS:
            titulo, _ = Titulo.objects.get_or_create(isbn=isbn, defaults={
                "nombre": nombre, "autor": autor, "categoria": categoria})
            for i in range(1, n + 1):
                Ejemplar.objects.get_or_create(codigo=f"{isbn[-5:].replace('-', '')}-{i:02d}",
                                               defaults={"titulo": titulo})

        # Un préstamo vigente y uno atrasado para mostrar reportes y sanciones.
        if not socios[0].prestamos.exists():
            hoy = timezone.localdate()
            clean_code = Titulo.objects.get(isbn="978-0-13-235088-4").ejemplares.first()
            servicios.registrar_prestamo(socios[0], clean_code, biblio, hoy=hoy - timedelta(days=20))
            cien = Titulo.objects.get(isbn="978-956-12-1234-5").ejemplares.first()
            servicios.registrar_prestamo(socios[1], cien, biblio, hoy=hoy - timedelta(days=3))

        self.stdout.write(self.style.SUCCESS("Datos de demostración cargados."))
        self.stdout.write(f"  Administrador:  admin / {PASSWORD_DEMO}")
        self.stdout.write(f"  Bibliotecario:  bibliotecario / {PASSWORD_DEMO}")
        self.stdout.write(f"  Socio:          juan.perez@correo.cl / {PASSWORD_DEMO}")
        self.stdout.write("  (Pedro Soto queda con solicitud pendiente de aprobación)")
