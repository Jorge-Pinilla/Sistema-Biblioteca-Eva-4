"""
Validaciones de entrada de socios.

Las funciones validar_rut y validar_correo provienen del proyecto de pruebas
unitarias de la Evaluación 2 (app/auxiliares/validaciones.py) y conservan la
misma firma y mensajes, de modo que los casos RUT-01 y RUT-02 siguen vigentes.
"""
import re

from django.core.exceptions import ValidationError

PATRON_RUT = r"^\d{1,3}(\.?\d{3})*-[0-9kK]$"
PATRON_CORREO = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
PATRON_TELEFONO = r"^\+?56\s?9\s?\d{4}\s?\d{4}$|^9\d{8}$"


def validar_rut(rut):
    """Retorna (rut, mensaje). Si el RUT no es válido retorna ('', mensaje)."""
    if not re.match(PATRON_RUT, rut):
        return "", "Formato de RUT incorrecto"

    rut_limpio = rut.replace(".", "").replace("-", "")
    dig_ver = rut_limpio[-1]
    num_rut = rut_limpio[:-1]

    multiplicador = 2
    suma = 0
    for num in reversed(num_rut):
        suma += int(num) * multiplicador
        multiplicador = 2 if multiplicador == 7 else multiplicador + 1

    final = 11 - (suma % 11)
    if final == 11:
        digito_calculado = "0"
    elif final == 10:
        digito_calculado = "K"
    else:
        digito_calculado = str(final)

    if digito_calculado == dig_ver.upper():
        return rut, "RUT válido"
    return "", "RUT inválido"


def validar_correo(correo):
    if not re.match(PATRON_CORREO, correo):
        return "", "Formato de correo incorrecto"
    return correo, "Formato de correo correcto"


def normalizar_rut(rut):
    """'12.345.678-5' -> '12345678-5' (forma canónica que se guarda en BD)."""
    limpio = rut.replace(".", "").replace("-", "").upper()
    return f"{limpio[:-1]}-{limpio[-1]}"


# Validadores para los campos de modelos/formularios de Django
def validador_rut(valor):
    rut, mensaje = validar_rut(valor)
    if not rut:
        raise ValidationError(mensaje, code="rut_invalido")


def validador_telefono(valor):
    if not re.match(PATRON_TELEFONO, valor.strip()):
        raise ValidationError(
            "Teléfono inválido. Use un celular chileno, por ejemplo +56 9 1234 5678.",
            code="telefono_invalido",
        )
