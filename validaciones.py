"""Validaciones de datos de entrada (RNF-01)."""
from datetime import date, datetime


def limpiar_rut(rut):
    return rut.replace(".", "").replace(" ", "").upper()


def rut_valido(rut):
    rut = limpiar_rut(rut)
    if "-" not in rut:
        return False

    partes = rut.split("-")
    if len(partes) != 2:
        return False

    cuerpo, dv = partes[0], partes[1]
    if not es_entero(cuerpo) or len(cuerpo) < 7 or len(cuerpo) > 8:
        return False
    if dv not in "0123456789K" or len(dv) != 1:
        return False

    suma = 0
    multiplo = 2
    for digito in reversed(cuerpo):
        suma += int(digito) * multiplo
        multiplo += 1
        if multiplo > 7:
            multiplo = 2

    resto = 11 - (suma % 11)
    if resto == 11:
        esperado = "0"
    elif resto == 10:
        esperado = "K"
    else:
        esperado = str(resto)

    return dv == esperado


def correo_valido(correo):
    correo = correo.strip()
    if " " in correo or correo.count("@") != 1:
        return False
    usuario, dominio = correo.split("@")
    if len(usuario) == 0 or "." not in dominio:
        return False
    partes_dominio = dominio.split(".")
    for parte in partes_dominio:
        if len(parte) == 0:
            return False
    return True


def telefono_valido(telefono):
    telefono = telefono.strip()
    if telefono.startswith("+"):
        telefono = telefono[1:]
    return telefono.isdigit() and 8 <= len(telefono) <= 12


def nombre_valido(nombre):
    nombre = nombre.strip()
    if len(nombre) < 2 or len(nombre) > 40:
        return False
    for caracter in nombre:
        if not (caracter.isalpha() or caracter == " "):
            return False
    return True


def texto_valido(texto):
    limpio = texto.strip()
    return 0 < len(limpio) <= 100


def contrasena_valida(contrasena):
    # bcrypt admite como máximo 72 bytes
    if len(contrasena) < 8 or len(contrasena.encode("utf-8")) > 72:
        return False
    tiene_letra = False
    tiene_numero = False
    for caracter in contrasena:
        if caracter.isalpha():
            tiene_letra = True
        elif caracter.isdigit():
            tiene_numero = True
    return tiene_letra and tiene_numero


def fecha_valida(fecha):
    if len(fecha) != 10:
        return False
    try:
        datetime.strptime(fecha, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def fecha_nacimiento_valida(fecha):
    return fecha_valida(fecha) and "1900-01-01" <= fecha < date.today().isoformat()


def fecha_futura(fecha):
    return fecha_valida(fecha) and fecha >= date.today().isoformat()


def es_entero(valor):
    # Solo dígitos 0-9 y con largo acotado (evita que int() o SQLite fallen)
    return valor.isascii() and valor.isdigit() and len(valor) <= 12


def entero_positivo(valor):
    return es_entero(valor) and int(valor) > 0


def entero_no_negativo(valor):
    return es_entero(valor)