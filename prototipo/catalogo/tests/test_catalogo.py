"""Pruebas del catálogo (RF-07 a RF-11)."""
from django.test import TestCase
from django.urls import reverse

from catalogo.models import Ejemplar, Titulo
from catalogo.servicios import cambiar_estado_ejemplar, eliminar_ejemplar, eliminar_titulo
from circulacion import servicios as circulacion
from usuarios.servicios import ReglaNegocioError
from usuarios.tests.fabricas import PASSWORD, crear_personal, crear_socio, crear_titulo


class TestBusqueda(TestCase):
    def setUp(self):
        crear_titulo()
        crear_titulo(isbn="978-0-13-235088-4", nombre="Clean Code", autor="Robert C. Martin",
                     categoria="Informática")

    def test_busqueda_por_filtros_sin_login(self):  # CAT-01 (RF-08)
        casos = [({"q": "clean"}, "Clean Code"), ({"autor": "garcía"}, "Cien años de soledad"),
                 ({"categoria": "inform"}, "Clean Code"), ({"isbn": "9780132350884"}, "Clean Code")]
        for filtros, esperado in casos:
            with self.subTest(filtros=filtros):
                r = self.client.get(reverse("catalogo:buscar"), filtros)
                self.assertEqual(r.status_code, 200)
                nombres = [t.nombre for t in r.context["pagina"]]
                self.assertEqual(nombres, [esperado])

    def test_busqueda_escapa_html(self):  # SEG-07 (OWASP A03 - XSS)
        crear_titulo(isbn="978-1-23-456789-7", nombre="<script>alert(1)</script>")
        r = self.client.get(reverse("catalogo:buscar"), {"q": "script"})
        self.assertNotContains(r, "<script>alert(1)</script>")
        self.assertContains(r, "&lt;script&gt;")

    def test_busqueda_inyeccion_sql_no_afecta(self):  # SEG-08 (OWASP A03 - SQLi)
        r = self.client.get(reverse("catalogo:buscar"), {"q": "' OR '1'='1"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.context["pagina"]), 0)
        self.assertEqual(Titulo.objects.count(), 2)


class TestGestionCatalogo(TestCase):
    def setUp(self):
        self.biblio = crear_personal()

    def test_bibliotecario_registra_titulo_con_validacion(self):  # CAT-02 (RF-07)
        self.client.login(username="biblio", password=PASSWORD)
        url = reverse("catalogo:titulo_crear")
        r = self.client.post(url, {"isbn": "123", "nombre": " ", "autor": "X", "categoria": "Y", "valor": "0"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("isbn", r.context["form"].errors)
        self.assertIn("nombre", r.context["form"].errors)
        r = self.client.post(url, {"isbn": "978-956-12-1234-5", "nombre": " Cien años ", "autor": "GGM",
                                   "categoria": "Novela", "valor": "12000"})
        titulo = Titulo.objects.get()
        self.assertEqual(titulo.nombre, "Cien años")
        self.assertRedirects(r, reverse("catalogo:titulo_detalle", args=[titulo.pk]))

    def test_socio_no_puede_registrar_titulos(self):  # SEG-09 (OWASP A01)
        crear_socio(0)
        self.client.login(username="socio0@correo.cl", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("catalogo:titulo_crear")).status_code, 403)

    def test_visitante_es_redirigido_a_login(self):  # SEG-10
        r = self.client.get(reverse("catalogo:titulo_crear"))
        self.assertRedirects(r, reverse("usuarios:login") + "?next=" + reverse("catalogo:titulo_crear"))

    def test_multiples_ejemplares_por_titulo(self):  # CAT-03 (RF-10)
        titulo = crear_titulo(ejemplares=3)
        self.assertEqual(titulo.ejemplares.count(), 3)
        self.assertTrue(all(e.estado == Ejemplar.Estado.DISPONIBLE for e in titulo.ejemplares.all()))

    def test_no_elimina_titulo_con_ejemplar_prestado(self):  # CAT-04 (RF-11)
        titulo = crear_titulo()
        circulacion.registrar_prestamo(crear_socio(0), titulo.ejemplares.first(), self.biblio)
        with self.assertRaises(ReglaNegocioError):
            eliminar_titulo(titulo, self.biblio)
        self.assertTrue(Titulo.objects.filter(pk=titulo.pk).exists())

    def test_ejemplar_dado_de_baja_se_conserva(self):  # CAT-05 (RF-11)
        ejemplar = crear_titulo().ejemplares.first()
        cambiar_estado_ejemplar(ejemplar, Ejemplar.Estado.BAJA, self.biblio)
        with self.assertRaises(ReglaNegocioError):
            eliminar_ejemplar(ejemplar, self.biblio)
        self.assertTrue(Ejemplar.objects.filter(pk=ejemplar.pk).exists())

    def test_elimina_titulo_sin_historial(self):  # CAT-06 (RF-07)
        titulo = crear_titulo(ejemplares=2)
        eliminar_titulo(titulo, self.biblio)
        self.assertFalse(Titulo.objects.exists())

    def test_estado_de_ejemplar_prestado_no_se_cambia_a_mano(self):  # CAT-07 (RF-09)
        ejemplar = crear_titulo().ejemplares.first()
        circulacion.registrar_prestamo(crear_socio(0), ejemplar, self.biblio)
        ejemplar.refresh_from_db()
        self.assertEqual(ejemplar.estado, Ejemplar.Estado.PRESTADO)
        with self.assertRaises(ReglaNegocioError):
            cambiar_estado_ejemplar(ejemplar, Ejemplar.Estado.DISPONIBLE, self.biblio)
