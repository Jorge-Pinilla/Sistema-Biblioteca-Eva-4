"""
Casos ISBN-01..03, TIT-01..03 y VAL-01..07 de la Evaluación 2,
migrados a Django con los mismos datos y resultados esperados.
"""
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from catalogo.validadores import validador_isbn, validar_isbn_libro, validar_titulo_libro, validar_valor_libro


class TestValidacionesLibro(SimpleTestCase):
    def test_isbn_libro_obligatorio_y_maximo(self):
        self.assertEqual(validar_isbn_libro(" "), (None, "El ISBN es obligatorio."))  # ISBN-01
        self.assertEqual(validar_isbn_libro("9" * 51), (None, "El ISBN no puede exceder 50 caracteres."))  # ISBN-02
        self.assertEqual(validar_isbn_libro(" 978-956-12-1234-5 ")[0], "978-956-12-1234-5")  # ISBN-03

    def test_titulo_libro_obligatorio_y_maximo(self):
        self.assertEqual(validar_titulo_libro(" "), (None, "El título es obligatorio."))  # TIT-01
        self.assertEqual(validar_titulo_libro("T" * 256), (None, "El título no puede exceder 255 caracteres."))  # TIT-02
        self.assertEqual(validar_titulo_libro(" Cien años de soledad ")[0], "Cien años de soledad")  # TIT-03

    def test_valor_libro_debe_ser_decimal_valido(self):
        self.assertEqual(validar_valor_libro("12.50"), (Decimal("12.50"), "Valor válido."))  # VAL-01
        casos = [
            ("", "El valor es obligatorio."),  # VAL-02
            ("-1", "El valor no puede ser negativo."),  # VAL-03
            ("1.234", "El valor admite como máximo dos decimales."),  # VAL-04
            ("NaN", "El valor debe ser un número finito."),  # VAL-05
            ("100000000", "El valor excede el máximo permitido."),  # VAL-06
            ("texto", "El valor debe ser numérico."),  # VAL-07
        ]
        for valor, mensaje in casos:
            with self.subTest(valor=valor):
                self.assertEqual(validar_valor_libro(valor), (None, mensaje))

    def test_validador_isbn_formato(self):  # ISBN-04 (nuevo)
        validador_isbn("978-956-12-1234-5")
        validador_isbn("0-306-40615-X")
        for malo in ("123", "978-956-12-1234-5-9", "ABCDEFGHIJ"):
            with self.subTest(isbn=malo), self.assertRaises(ValidationError):
                validador_isbn(malo)
