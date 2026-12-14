"""Pruebas de reportes (RF-25 a RF-28) e incidencias (RF-30)."""
from datetime import date, timedelta

from django.test import TestCase
from django.urls import reverse

from circulacion import servicios
from incidencias.models import Incidencia
from reportes import servicios as reportes
from reportes.views import _sin_formula
from usuarios.tests.fabricas import PASSWORD, crear_personal, crear_socio, crear_titulo

HOY = date(2026, 12, 1)


class TestReportes(TestCase):
    def setUp(self):
        self.biblio = crear_personal()
        self.s0, self.s1 = crear_socio(0), crear_socio(1)
        self.cien = crear_titulo(ejemplares=2)
        self.clean = crear_titulo(isbn="978-0-13-235088-4", nombre="Clean Code", ejemplares=1)
        e1, e2 = self.cien.ejemplares.all()
        servicios.registrar_prestamo(self.s0, e1, self.biblio, hoy=HOY)
        servicios.registrar_prestamo(self.s1, e2, self.biblio, hoy=HOY - timedelta(days=30))  # atrasado
        servicios.registrar_prestamo(self.s0, self.clean.ejemplares.first(), self.biblio, hoy=HOY)

    def test_libros_mas_prestados(self):  # REP-01 (RF-25)
        ranking = list(reportes.libros_mas_prestados(HOY - timedelta(days=40), HOY))
        self.assertEqual(ranking[0].nombre, "Cien años de soledad")
        self.assertEqual(ranking[0].total, 2)
        solo_hoy = list(reportes.libros_mas_prestados(HOY, HOY))
        self.assertEqual({t.nombre: t.total for t in solo_hoy}, {"Cien años de soledad": 1, "Clean Code": 1})

    def test_socios_con_prestamos_vigentes_y_atrasados(self):  # REP-02 (RF-26)
        filas = {s.pk: (s.vigentes, s.atrasados) for s in reportes.socios_con_prestamos_vigentes()}
        self.assertEqual(filas[self.s0.pk][0], 2)
        self.assertEqual(filas[self.s1.pk], (1, 1))

    def test_historial_filtrado_por_periodo(self):  # REP-03 (RF-27)
        self.assertEqual(reportes.historial_prestamos(HOY, HOY).count(), 2)
        self.assertEqual(reportes.historial_prestamos(HOY - timedelta(days=31), HOY - timedelta(days=1)).count(), 1)

    def test_socios_con_mas_prestamos_concurrentes(self):  # REP-04 (RF-28)
        ranking = list(reportes.socios_mas_prestamos_concurrentes())
        self.assertEqual(ranking[0], self.s0)
        self.assertEqual(ranking[0].concurrentes, 2)

    def test_panel_y_csv(self):  # REP-05
        self.client.login(username="biblio", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("reportes:panel")).status_code, 200)
        r = self.client.get(reverse("reportes:historial"), {"desde": "2026-10-01", "hasta": "2026-12-31", "formato": "csv"})
        self.assertEqual(r["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn("Clean Code", r.content.decode("utf-8"))

    def test_fechas_invalidas_no_rompen_el_reporte(self):  # REP-06 (manejo de errores)
        self.client.login(username="biblio", password=PASSWORD)
        r = self.client.get(reverse("reportes:panel"), {"desde": "no-es-fecha", "hasta": "2026-99-99"})
        self.assertEqual(r.status_code, 200)

    def test_csv_neutraliza_formulas(self):  # SEG-17 (CSV injection)
        self.assertEqual(_sin_formula("=HYPERLINK(\"x\")"), "'=HYPERLINK(\"x\")")
        self.assertEqual(_sin_formula("Rayuela"), "Rayuela")


class TestIncidencias(TestCase):
    def test_reportar_y_dar_seguimiento(self):  # BUG-01 (RF-30)
        socio = crear_socio(0)
        crear_personal()
        self.client.login(username=socio.usuario.username, password=PASSWORD)
        self.client.post(reverse("incidencias:reportar"), {
            "titulo": "No carga el catálogo", "descripcion": "Al filtrar por autor aparece un error.",
            "pagina": "/catalogo/"})
        incidencia = Incidencia.objects.get()
        self.assertEqual(incidencia.estado, Incidencia.Estado.ABIERTA)
        self.assertEqual(incidencia.reportado_por, socio.usuario)

        self.client.login(username="biblio", password=PASSWORD)
        self.client.post(reverse("incidencias:detalle", args=[incidencia.pk]),
                         {"estado": "RESUELTA", "nota": "Se corrigió el filtro."})
        incidencia.refresh_from_db()
        self.assertEqual(incidencia.estado, Incidencia.Estado.RESUELTA)
        self.assertIn("Se corrigió el filtro.", incidencia.seguimiento)
