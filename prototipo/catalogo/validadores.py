"""
Validaciones de datos del catálogo.

Provienen del proyecto de pruebas unitarias de la Evaluación 2
(app/auxiliares/validaciones.py). Se mantienen la firma y los mensajes para que
los casos ISBN-01..03, TIT-01..03 y VAL-01..07 sigan siendo válidos en Django.
"""
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError


def _validar_texto_libro(valor, nombre_campo, maximo=None):
    valor = valor.strip()
    if not valor:
        return None, f"El {nombre_campo} es obligatorio."
    if maximo is not None and len(valor) > maximo:
        return None, f"El {nombre_campo} no puede exceder {maximo} caracteres."
    return valor, f"{nombre_campo.capitalize()} válido."


def validar_isbn_libro(isbn):
    return _validar_texto_libro(isbn, "ISBN", 50)


def validar_titulo_libro(titulo):
    return _validar_texto_libro(titulo, "título", 255)


def validar_autor_libro(autor):
    return _validar_texto_libro(autor, "autor", 200)


def validar_valor_libro(valor):
    valor = valor.strip()
    if not valor:
        return None, "El valor es obligatorio."
    try:
        valor = Decimal(valor)
    except InvalidOperation:
        return None, "El valor debe ser numérico."
    if not valor.is_finite():
        return None, "El valor debe ser un número finito."
    if valor < 0:
        return None, "El valor no puede ser negativo."
    if valor.as_tuple().exponent < -2:
        return None, "El valor admite como máximo dos decimales."
    if valor > Decimal("99999999.99"):
        return None, "El valor excede el máximo permitido."
    return valor, "Valor válido."


def validador_isbn(valor):
    """Validador Django: ISBN-10 o ISBN-13 (dígitos, guiones y X final)."""
    limpio, mensaje = validar_isbn_libro(valor)
    if limpio is None:
        raise ValidationError(mensaje)
    digitos = limpio.replace("-", "").replace(" ", "").upper()
    if len(digitos) not in (10, 13) or not (digitos[:-1].isdigit() and (digitos[-1].isdigit() or digitos[-1] == "X")):
        raise ValidationError("El ISBN debe tener 10 o 13 dígitos (se permiten guiones).")
