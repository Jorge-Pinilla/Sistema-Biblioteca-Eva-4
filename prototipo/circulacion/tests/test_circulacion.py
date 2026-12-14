"""Pruebas de préstamos, devoluciones, reservas, sanciones y notificaciones (RF-12 a RF-24, RF-29)."""
from datetime import date, timedelta

from django.core import mail
from django.test import TestCase
from django.urls import reverse

from auditoria.models import RegistroAuditoria
from catalogo.models import Ejemplar
from circulacion import servicios
from circulacion.models import Notificacion, Reserva
from usuarios.models import ParametrosSistema, Socio
from usuarios.servicios import ReglaNegocioError
from usuarios.tests.fabricas import PASSWORD, crear_personal, crear_socio, crear_titulo

HOY = date(2026, 12, 1)


class BaseCirculacion(TestCase):
    def setUp(self):
        self.biblio = crear_personal()
        self.socio = crear_socio(0)
        self.otro = crear_socio(1)
        self.titulo = crear_titulo(ejemplares=1)
        self.ejemplar = self.titulo.ejemplares.first()
        self.p = ParametrosSistema.obtener()  # plazo 14, límite 3, 2 renov., retiro 3, $500/día, 1 día susp./día

    def prestar(self, socio=None, ejemplar=None, hoy=HOY):
        return servicios.registrar_prestamo(socio or self.socio, ejemplar or self.ejemplar, self.biblio, hoy=hoy)


class TestPrestamos(BaseCirculacion):
    def test_registrar_prestamo(self):  # PRE-01 (RF-12)
        prestamo = self.prestar()
        self.ejemplar.refresh_from_db()
        self.assertEqual(self.ejemplar.estado, Ejemplar.Estado.PRESTADO)
        self.assertEqual(prestamo.fecha_vencimiento, HOY + timedelta(days=14))

    def test_limite_de_prestamos(self):  # PRE-02 (RF-12)
        self.p.limite_prestamos = 1
        self.p.save()
        self.prestar()
        otro_ejemplar = crear_titulo(isbn="978-0-13-235088-4", nombre="Clean Code").ejemplares.first()
        with self.assertRaisesMessage(ReglaNegocioError, "límite"):
            self.prestar(ejemplar=otro_ejemplar)

    def test_no_presta_con_multa_pendiente(self):  # PRE-03 (RF-12)
        prestamo = self.prestar(hoy=HOY - timedelta(days=20))
        servicios.registrar_devolucion(prestamo, self.biblio, hoy=HOY)  # 6 días de atraso
        servicios.levantar_suspension(self.socio.suspensiones.get(), self.biblio)
        with self.assertRaisesMessage(ReglaNegocioError, "multas pendientes"):
            self.prestar()

    def test_no_presta_con_suspension_vigente(self):  # PRE-04 (RF-12)
        prestamo = self.prestar(hoy=HOY - timedelta(days=20))
        _, multa, _ = servicios.registrar_devolucion(prestamo, self.biblio, hoy=HOY)
        servicios.pagar_multa(multa, self.biblio)
        with self.assertRaisesMessage(ReglaNegocioError, "suspendido"):
            self.prestar(hoy=HOY + timedelta(days=1))

    def test_no_presta_ejemplar_no_disponible(self):  # PRE-05 (RF-09/RF-12)
        self.prestar()
        with self.assertRaisesMessage(ReglaNegocioError, "no está disponible"):
            self.prestar(socio=self.otro)

    def test_no_presta_a_socio_inactivo(self):  # PRE-06 (RF-12)
        pendiente = crear_socio(2, estado=Socio.Estado.PENDIENTE)
        with self.assertRaisesMessage(ReglaNegocioError, "no está activo"):
            self.prestar(socio=pendiente)

    def test_prestamo_desde_formulario_en_pocos_pasos(self):  # PRE-07 (RNF-04)
        self.client.login(username="biblio", password=PASSWORD)
        r = self.client.post(reverse("circulacion:prestamo_registrar"),
                             {"rut": "12.345.678-5", "codigo": self.ejemplar.codigo.lower()})
        self.assertRedirects(r, reverse("circulacion:prestamos"))
        self.assertEqual(self.socio.prestamos_vigentes().count(), 1)


class TestDevoluciones(BaseCirculacion):
    def test_devolucion_a_tiempo(self):  # DEV-01 (RF-13)
        prestamo = self.prestar()
        prestamo, multa, suspension = servicios.registrar_devolucion(prestamo, self.biblio, hoy=HOY + timedelta(days=5))
        self.ejemplar.refresh_from_db()
        self.assertEqual(self.ejemplar.estado, Ejemplar.Estado.DISPONIBLE)
        self.assertIsNone(multa)
        self.assertIsNone(suspension)

    def test_devolucion_con_atraso_calcula_sanciones(self):  # DEV-02 (RF-19)
        prestamo = self.prestar()
        _, multa, suspension = servicios.registrar_devolucion(prestamo, self.biblio, hoy=HOY + timedelta(days=17))
        self.assertEqual(multa.dias_atraso, 3)
        self.assertEqual(multa.monto, 1500)
        self.assertEqual(suspension.dias, 3)
        self.assertEqual(suspension.fecha_fin, HOY + timedelta(days=19))

    def test_parametros_en_cero_no_sancionan(self):  # DEV-03 (RF-19)
        self.p.multa_por_dia = 0
        self.p.suspension_por_dia = 0
        self.p.save()
        prestamo = self.prestar()
        _, multa, suspension = servicios.registrar_devolucion(prestamo, self.biblio, hoy=HOY + timedelta(days=30))
        self.assertIsNone(multa)
        self.assertIsNone(suspension)

    def test_no_devuelve_dos_veces(self):  # DEV-04
        prestamo = self.prestar()
        servicios.registrar_devolucion(prestamo, self.biblio, hoy=HOY)
        with self.assertRaises(ReglaNegocioError):
            servicios.registrar_devolucion(prestamo, self.biblio, hoy=HOY)

    def test_pago_multa_y_levantar_suspension(self):  # SAN-01 (RF-20)
        prestamo = self.prestar()
        _, multa, suspension = servicios.registrar_devolucion(prestamo, self.biblio, hoy=HOY + timedelta(days=16))
        servicios.pagar_multa(multa, self.biblio, hoy=HOY + timedelta(days=16))
        servicios.levantar_suspension(suspension, self.biblio)
        self.assertFalse(self.socio.multas_pendientes().exists())
        self.assertIsNone(self.socio.suspension_vigente(HOY + timedelta(days=16)))
        servicios.verificar_puede_prestar(self.socio, HOY + timedelta(days=16))  # ya puede pedir prestado


class TestRenovaciones(BaseCirculacion):
    def test_renovacion_extiende_plazo(self):  # REN-01 (RF-14)
        prestamo = self.prestar()
        servicios.renovar_prestamo(prestamo, self.biblio, hoy=HOY + timedelta(days=10))
        self.assertEqual(prestamo.fecha_vencimiento, HOY + timedelta(days=28))
        self.assertEqual(prestamo.renovaciones, 1)

    def test_maximo_de_renovaciones(self):  # REN-02 (RF-14)
        prestamo = self.prestar()
        servicios.renovar_prestamo(prestamo, self.biblio, hoy=HOY)
        servicios.renovar_prestamo(prestamo, self.biblio, hoy=HOY)
        with self.assertRaisesMessage(ReglaNegocioError, "máximo"):
            servicios.renovar_prestamo(prestamo, self.biblio, hoy=HOY)

    def test_no_renueva_con_reserva_de_otro_socio(self):  # REN-03 (RF-14)
        prestamo = self.prestar()
        servicios.crear_reserva(self.otro, self.titulo)
        with self.assertRaisesMessage(ReglaNegocioError, "reservas pendientes"):
            servicios.renovar_prestamo(prestamo, self.biblio, hoy=HOY)

    def test_socio_no_renueva_prestamo_ajeno(self):  # SEG-11 (OWASP A01)
        prestamo = self.prestar()
        with self.assertRaises(ReglaNegocioError):
            servicios.renovar_prestamo(prestamo, self.otro.usuario, hoy=HOY)


class TestReservas(BaseCirculacion):
    def test_solo_se_reserva_si_no_hay_disponibles(self):  # RES-01 (RF-15)
        with self.assertRaisesMessage(ReglaNegocioError, "disponibles"):
            servicios.crear_reserva(self.otro, self.titulo)
        self.prestar()
        reserva = servicios.crear_reserva(self.otro, self.titulo)
        self.assertEqual(reserva.estado, Reserva.Estado.PENDIENTE)

    def test_cola_en_orden_de_solicitud_y_aviso_por_correo(self):  # RES-02 (RF-17, RF-24)
        prestamo = self.prestar()
        tercero = crear_socio(2)
        r1 = servicios.crear_reserva(self.otro, self.titulo)
        r2 = servicios.crear_reserva(tercero, self.titulo)
        servicios.registrar_devolucion(prestamo, self.biblio, hoy=HOY + timedelta(days=3))
        r1.refresh_from_db()
        r2.refresh_from_db()
        self.ejemplar.refresh_from_db()
        self.assertEqual(r1.estado, Reserva.Estado.LISTA)
        self.assertEqual(r1.fecha_limite_retiro, HOY + timedelta(days=6))
        self.assertEqual(r2.estado, Reserva.Estado.PENDIENTE)
        self.assertEqual(self.ejemplar.estado, Ejemplar.Estado.RESERVADO)
        self.assertEqual(mail.outbox[-1].to, [self.otro.usuario.email])
        # el ejemplar reservado solo se presta al socio de la reserva
        with self.assertRaisesMessage(ReglaNegocioError, "reservado para otro socio"):
            self.prestar(socio=tercero, hoy=HOY + timedelta(days=3))
        self.prestar(socio=self.otro, hoy=HOY + timedelta(days=4))
        r1.refresh_from_db()
        self.assertEqual(r1.estado, Reserva.Estado.COMPLETADA)

    def test_reserva_vencida_pasa_al_siguiente(self):  # RES-03 (RF-17)
        prestamo = self.prestar()
        tercero = crear_socio(2)
        r1 = servicios.crear_reserva(self.otro, self.titulo)
        r2 = servicios.crear_reserva(tercero, self.titulo)
        servicios.registrar_devolucion(prestamo, self.biblio, hoy=HOY)
        anuladas = servicios.procesar_reservas_vencidas(hoy=HOY + timedelta(days=4))
        r1.refresh_from_db()
        r2.refresh_from_db()
        self.assertEqual(anuladas, 1)
        self.assertEqual(r1.estado, Reserva.Estado.VENCIDA)
        self.assertEqual(r2.estado, Reserva.Estado.LISTA)
        self.assertEqual(r2.ejemplar_asignado, self.ejemplar)

    def test_cancelar_reserva_propia_y_ajena(self):  # RES-04 (RF-16)
        self.prestar()
        reserva = servicios.crear_reserva(self.otro, self.titulo)
        with self.assertRaises(ReglaNegocioError):
            servicios.cancelar_reserva(reserva, self.socio.usuario)  # ajena
        servicios.cancelar_reserva(reserva, self.otro.usuario)
        reserva.refresh_from_db()
        self.assertEqual(reserva.estado, Reserva.Estado.CANCELADA)

    def test_cancelar_reserva_ajena_por_url_devuelve_403(self):  # SEG-12 (OWASP A01, IDOR)
        self.prestar()
        reserva = servicios.crear_reserva(self.otro, self.titulo)
        self.client.login(username=self.socio.usuario.username, password=PASSWORD)
        r = self.client.post(reverse("circulacion:reserva_cancelar", args=[reserva.pk]))
        self.assertEqual(r.status_code, 403)

    def test_reserva_desde_la_web(self):  # RES-05 (RF-15)
        self.prestar()
        self.client.login(username=self.otro.usuario.username, password=PASSWORD)
        self.client.post(reverse("circulacion:reserva_crear", args=[self.titulo.pk]))
        self.assertTrue(Reserva.objects.filter(socio=self.otro, titulo=self.titulo).exists())


class TestNotificacionesYAuditoria(BaseCirculacion):
    def test_recordatorio_antes_del_vencimiento(self):  # NOT-01 (RF-21, RF-22)
        self.prestar()
        self.assertEqual(servicios.enviar_recordatorios(hoy=HOY + timedelta(days=12)), 1)
        self.assertEqual(servicios.enviar_recordatorios(hoy=HOY + timedelta(days=13)), 0)  # no se repite
        self.assertEqual(Notificacion.objects.get().tipo, Notificacion.Tipo.RECORDATORIO)
        self.assertIn("Biblioteca", mail.outbox[0].from_email)

    def test_aviso_de_atraso_con_sancion(self):  # NOT-02 (RF-23)
        self.prestar()
        servicios.enviar_avisos_atraso(hoy=HOY + timedelta(days=16))
        self.assertIn("2 día(s) de atraso", mail.outbox[0].body)
        self.assertIn("$1000", mail.outbox[0].body)

    def test_auditoria_registra_funcionario_y_fecha(self):  # AUD-01 (RF-29)
        prestamo = self.prestar()
        servicios.renovar_prestamo(prestamo, self.biblio, hoy=HOY)
        servicios.registrar_devolucion(prestamo, self.biblio, hoy=HOY)
        acciones = list(RegistroAuditoria.objects.filter(usuario=self.biblio).values_list("accion", flat=True))
        for accion in ("PRESTAMO", "RENOVACION", "DEVOLUCION"):
            self.assertIn(accion, acciones)
        self.assertTrue(all(r.fecha_hora for r in RegistroAuditoria.objects.all()))


class TestSeguridadVistas(BaseCirculacion):
    def test_socio_no_accede_a_modulos_del_personal(self):  # SEG-13 (OWASP A01)
        self.client.login(username=self.socio.usuario.username, password=PASSWORD)
        for nombre in ("circulacion:prestamos", "circulacion:prestamo_registrar", "circulacion:sanciones",
                       "usuarios:socios", "reportes:panel", "auditoria:listado"):
            with self.subTest(url=nombre):
                self.assertEqual(self.client.get(reverse(nombre)).status_code, 403)

    def test_acciones_requieren_post(self):  # SEG-14
        prestamo = self.prestar()
        self.client.login(username="biblio", password=PASSWORD)
        r = self.client.get(reverse("circulacion:prestamo_devolver", args=[prestamo.pk]))
        self.assertEqual(r.status_code, 405)

    def test_post_sin_token_csrf_es_rechazado(self):  # SEG-15 (CSRF)
        from django.test import Client

        cliente = Client(enforce_csrf_checks=True)
        cliente.login(username="biblio", password=PASSWORD)
        r = cliente.post(reverse("circulacion:prestamo_registrar"), {"rut": "12.345.678-5", "codigo": "X"})
        self.assertEqual(r.status_code, 403)

    def test_redireccion_externa_bloqueada(self):  # SEG-16 (open redirect)
        prestamo = self.prestar()
        self.client.login(username="biblio", password=PASSWORD)
        r = self.client.post(reverse("circulacion:prestamo_renovar", args=[prestamo.pk]),
                             {"next": "https://sitio-malicioso.com/"})
        self.assertEqual(r["Location"], reverse("circulacion:prestamos"))
