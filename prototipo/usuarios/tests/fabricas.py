"""Datos de prueba reutilizables por las pruebas de todos los módulos."""
from catalogo.models import Ejemplar, Titulo
from usuarios.models import Socio, Usuario

PASSWORD = "ClaveSegura.2026"

# RUTs con dígito verificador correcto
RUTS = ["12345678-5", "11111111-1", "22222222-2", "33333333-3", "44444444-4"]


def crear_personal(username="biblio", rol=Usuario.Rol.BIBLIOTECARIO):
    u = Usuario(username=username, email=f"{username}@biblioteca.cl", first_name=username.title(),
                last_name="Prueba", rol=rol)
    u.set_password(PASSWORD)
    u.save()
    return u


def crear_socio(n=0, estado=Socio.Estado.ACTIVO):
    email = f"socio{n}@correo.cl"
    u = Usuario(username=email, email=email, first_name=f"Socio{n}", last_name="Prueba",
                telefono="+56 9 1234 5678", rol=Usuario.Rol.SOCIO, is_active=estado == Socio.Estado.ACTIVO)
    u.set_password(PASSWORD)
    u.save()
    return Socio.objects.create(usuario=u, rut=RUTS[n], estado=estado)


def crear_titulo(isbn="978-956-12-1234-5", nombre="Cien años de soledad", ejemplares=1,
                 autor="Gabriel García Márquez", categoria="Novela"):
    titulo = Titulo.objects.create(isbn=isbn, nombre=nombre, autor=autor, categoria=categoria)
    for i in range(ejemplares):
        Ejemplar.objects.create(titulo=titulo, codigo=f"{isbn[-4:]}-{i + 1:02d}")
    return titulo
