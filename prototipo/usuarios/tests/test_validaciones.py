"""
Casos RUT-01 y RUT-02 de la Evaluación 2 (tests/test_validaciones.py),
migrados a Django sin cambiar datos ni resultados esperados, más casos nuevos.
"""
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from usuarios.validadores import (normalizar_rut, validador_rut, validador_telefono, validar_correo,
                                  validar_rut)


class TestValidarRut(SimpleTestCase):
    def test_rut_valido(self):  # RUT-01
        self.assertEqual(validar_rut("12.345.678-5"), ("12.345.678-5", "RUT válido"))

    def test_rut_invalido(self):  # RUT-02
        self.assertEqual(validar_rut("11.111.111-9"), ("", "RUT inválido"))

    def test_rut_formato_incorrecto(self):  # RUT-03
        self.assertEqual(validar_rut("12345678"), ("", "Formato de RUT incorrecto"))
        self.assertEqual(validar_rut("abc-1"), ("", "Formato de RUT incorrecto"))

    def test_rut_con_k_minuscula(self):  # RUT-04 (DV = K)
        self.assertEqual(validar_rut("10.000.013-k")[1], "RUT válido")

    def test_normalizar_rut(self):  # RUT-05
        self.assertEqual(normalizar_rut("12.345.678-5"), "12345678-5")

    def test_validador_django_lanza_error(self):  # RUT-06
        with self.assertRaises(ValidationError):
            validador_rut("11.111.111-9")


class TestOtrasValidaciones(SimpleTestCase):
    def test_correo(self):  # COR-01
        self.assertEqual(validar_correo("juan@gmail.com")[1], "Formato de correo correcto")
        self.assertEqual(validar_correo("juan@gmail")[0], "")

    def test_telefono(self):  # TEL-01
        validador_telefono("+56 9 1234 5678")
        validador_telefono("912345678")
        with self.assertRaises(ValidationError):
            validador_telefono("12345")
