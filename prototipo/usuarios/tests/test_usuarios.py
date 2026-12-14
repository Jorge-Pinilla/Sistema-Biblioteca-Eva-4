"""Pruebas de gestión de usuarios y autenticación (RF-01 a RF-06, RF-18)."""
from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from circulacion import servicios as circulacion
from usuarios.models import ParametrosSistema, Socio, Usuario
from usuarios.servicios import ReglaNegocioError, dar_de_baja_socio

from .fabricas import PASSWORD, crear_personal, crear_socio, crear_titulo


class TestModeloSocio(TestCase):
    def test_creacion_socio(self):  # Socio-01 (Evaluación 2, adaptado a Django)
        socio = crear_socio(0)
        self.assertEqual(socio.rut, "12345678-5")
        self.assertNotEqual(socio.rut, "12.345.678-9")
        self.assertEqual(socio.usuario.first_name, "Socio0")
        self.assertNotEqual(socio.usuario.first_name, "Hola")

    def test_rut_enmascarado(self):  # USR-10 protección de datos (RNF-10)
        self.assertEqual(crear_socio(0).rut_enmascarado, "*****678-5")

    def test_password_se_guarda_cifrada(self):  # SEG-01 (RNF-01)
        socio = crear_socio(0)
        self.assertNotEqual(socio.usuario.password, PASSWORD)
        self.assertTrue(socio.usuario.password.startswith(("pbkdf2_sha256$", "argon2", "bcrypt")))
        self.assertTrue(socio.usuario.check_password(PASSWORD))


class TestAutenticacion(TestCase):
    def setUp(self):
        cache.clear()
        self.socio = crear_socio(0)

    def test_login_correcto(self):  # USR-01 (RF-01)
        r = self.client.post(reverse("usuarios:login"), {"username": "socio0@correo.cl", "password": PASSWORD})
        self.assertRedirects(r, reverse("inicio"))

    def test_login_incorrecto_mensaje_generico(self):  # USR-02
        r = self.client.post(reverse("usuarios:login"), {"username": "socio0@correo.cl", "password": "mala"})
        self.assertContains(r, "Usuario o contraseña incorrectos.")

    def test_bloqueo_tras_intentos_fallidos(self):  # SEG-02 (OWASP A07)
        datos = {"username": "socio0@correo.cl", "password": "mala"}
        for _ in range(5):
            self.client.post(reverse("usuarios:login"), datos)
        r = self.client.post(reverse("usuarios:login"), {"username": "socio0@correo.cl", "password": PASSWORD})
        self.assertContains(r, "Demasiados intentos fallidos")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_visitante_consulta_catalogo_sin_login(self):  # USR-03 (RF-01 / RF-08)
        self.assertEqual(self.client.get(reverse("catalogo:buscar")).status_code, 200)

    def test_logout_solo_por_post(self):  # SEG-03
        self.client.login(username="socio0@correo.cl", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("usuarios:logout")).status_code, 405)
        self.client.post(reverse("usuarios:logout"))
        self.assertNotIn("_auth_user_id", self.client.session)


class TestRegistroSocio(TestCase):
    def setUp(self):
        cache.clear()
        self.datos = {
            "first_name": "Ana", "last_name": "Rojas", "rut": "12.345.678-5", "email": "ana@correo.cl",
            "telefono": "+56 9 8765 4321", "password1": "UnaClave.Segura99", "password2": "UnaClave.Segura99",
        }

    def test_solicitud_queda_pendiente_y_no_puede_ingresar(self):  # USR-04 (RF-03)
        r = self.client.post(reverse("usuarios:registro"), self.datos)
        self.assertRedirects(r, reverse("usuarios:login"))
        socio = Socio.objects.get(rut="12345678-5")
        self.assertEqual(socio.estado, Socio.Estado.PENDIENTE)
        self.assertFalse(socio.usuario.is_active)
        self.assertFalse(self.client.login(username="ana@correo.cl", password="UnaClave.Segura99"))

    def test_registro_valida_rut_correo_y_telefono(self):  # USR-05 (RF-03, validación de entradas)
        malos = dict(self.datos, rut="11.111.111-9", email="ana@", telefono="123")
        r = self.client.post(reverse("usuarios:registro"), malos)
        self.assertEqual(r.status_code, 200)
        form = r.context["form"]
        self.assertIn("rut", form.errors)
        self.assertIn("email", form.errors)
        self.assertIn("telefono", form.errors)
        self.assertFalse(Socio.objects.exists())

    def test_registro_rechaza_contrasena_debil(self):  # SEG-04
        r = self.client.post(reverse("usuarios:registro"), dict(self.datos, password1="123", password2="123"))
        self.assertIn("password1", r.context["form"].errors)

    def test_bibliotecario_aprueba_solicitud(self):  # USR-06 (RF-03)
        self.client.post(reverse("usuarios:registro"), self.datos)
        socio = Socio.objects.get(rut="12345678-5")
        crear_personal()
        self.client.login(username="biblio", password=PASSWORD)
        self.client.post(reverse("usuarios:socio_aprobar", args=[socio.pk]))
        socio.refresh_from_db()
        self.assertEqual(socio.estado, Socio.Estado.ACTIVO)
        self.assertTrue(socio.usuario.is_active)


class TestBajaSocio(TestCase):
    def setUp(self):
        self.biblio = crear_personal()
        self.socio = crear_socio(0)

    def test_no_permite_baja_con_prestamo_vigente(self):  # USR-07 (RF-04)
        titulo = crear_titulo()
        circulacion.registrar_prestamo(self.socio, titulo.ejemplares.first(), self.biblio)
        with self.assertRaisesMessage(ReglaNegocioError, "préstamos vigentes"):
            dar_de_baja_socio(self.socio, self.biblio)

    def test_baja_sin_pendientes(self):  # USR-08 (RF-04)
        dar_de_baja_socio(self.socio, self.biblio)
        self.socio.refresh_from_db()
        self.assertEqual(self.socio.estado, Socio.Estado.BAJA)
        self.assertFalse(self.socio.usuario.is_active)


class TestRecuperarPassword(TestCase):
    def test_envia_enlace_al_correo(self):  # USR-09 (RF-05)
        crear_socio(0)
        r = self.client.post(reverse("usuarios:password_reset"), {"email": "socio0@correo.cl"})
        self.assertRedirects(r, reverse("usuarios:password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/cuentas/recuperar/", mail.outbox[0].body)

    def test_correo_inexistente_no_revela_informacion(self):  # SEG-05
        r = self.client.post(reverse("usuarios:password_reset"), {"email": "noexiste@correo.cl"})
        self.assertRedirects(r, reverse("usuarios:password_reset_done"))
        self.assertEqual(len(mail.outbox), 0)


class TestAdministracion(TestCase):
    def setUp(self):
        self.admin = crear_personal("admin", Usuario.Rol.ADMINISTRADOR)
        self.client.login(username="admin", password=PASSWORD)

    def test_admin_crea_y_desactiva_bibliotecario(self):  # ADM-01 (RF-06)
        self.client.post(reverse("usuarios:personal"), {
            "username": "nuevo", "first_name": "Nuevo", "last_name": "Funcionario",
            "email": "nuevo@biblioteca.cl", "rol": "BIBLIOTECARIO", "password": "OtraClave.Segura77"})
        nuevo = Usuario.objects.get(username="nuevo")
        self.assertEqual(nuevo.rol, Usuario.Rol.BIBLIOTECARIO)
        self.client.post(reverse("usuarios:personal_estado", args=[nuevo.pk]))
        nuevo.refresh_from_db()
        self.assertFalse(nuevo.is_active)

    def test_admin_configura_parametros(self):  # ADM-02 (RF-18)
        datos = {"plazo_prestamo_dias": 7, "limite_prestamos": 2, "max_renovaciones": 1,
                 "plazo_retiro_reserva_dias": 2, "multa_por_dia": 0, "suspension_por_dia": 2,
                 "dias_aviso_vencimiento": 1}
        self.client.post(reverse("usuarios:parametros"), datos)
        p = ParametrosSistema.obtener()
        self.assertEqual((p.plazo_prestamo_dias, p.multa_por_dia, p.suspension_por_dia), (7, 0, 2))

    def test_bibliotecario_no_accede_a_parametros(self):  # SEG-06 (OWASP A01)
        crear_personal("biblio")
        self.client.login(username="biblio", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("usuarios:parametros")).status_code, 403)
