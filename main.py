"""Viajes Aventura - Aplicación de consola."""
import getpass
from base_datos import BaseDatos
from modelos import Administrador, Cliente, Usuario, pesos
from validaciones import (contrasena_valida, correo_valido, entero_no_negativo,
                          entero_positivo, es_entero, fecha_futura,
                          fecha_nacimiento_valida, fecha_valida, limpiar_rut,
                          nombre_valido, rut_valido, telefono_valido, texto_valido)

# Hash señuelo: un RUT inexistente tarda lo mismo que una clave incorrecta
HASH_SENUELO = Usuario.generar_hash("sin-usuario-0")


# ------------------------------------------------------------------ Utilidades
def pedir(mensaje, funcion_validar, error, actual=None):
    """Pide un dato en bucle hasta que pase la validación."""
    while True:
        valor = input(mensaje).strip()
        if valor == "" and actual is not None:
            return str(actual)
        if funcion_validar(valor):
            return valor
        print(error)


def pedir_clave():
    while True:
        clave = getpass.getpass("Contraseña (mínimo 8 caracteres, con letras y números): ")
        if contrasena_valida(clave):
            return clave
        print("Contraseña inválida: 8 a 72 caracteres, con letras y números.")


def mostrar(lista, mensaje_vacio):
    if len(lista) == 0:
        print(mensaje_vacio)
    else:
        for elemento in lista:
            print(elemento)


# ---------------------------------------------------------------- Autenticación
def registrar_cliente(bd):
    print("\n--- Registro de cliente ---")
    campos = [
        (input, "RUT (ej. 12345678-5): ", rut_valido, "RUT inválido."),
        (input, "Nombre: ", nombre_valido, "Nombre inválido."),
        (input, "Apellido paterno: ", nombre_valido, "Apellido inválido."),
        (input, "Apellido materno: ", nombre_valido, "Apellido inválido."),
        (input, "Fecha de nacimiento (AAAA-MM-DD): ", fecha_nacimiento_valida,
         "Fecha inválida. Use el formato AAAA-MM-DD."),
        (input, "Teléfono (8 a 12 dígitos): ", telefono_valido, "Teléfono inválido."),
        (input, "Correo: ", correo_valido, "Correo inválido."),
        (getpass.getpass, "Contraseña (8 a 72 caracteres, con letras y números): ",
         contrasena_valida, "Contraseña inválida."),
    ]

    datos = []
    errores = 0
    for leer, mensaje, validar, error in campos:
        while True:
            valor = leer(mensaje)
            if leer == input:
                valor = valor.strip()
            if validar(valor):
                break
            errores += 1
            print(error)
            if errores == 3:
                print("Demasiados errores. Registro cancelado.")
                return
        datos.append(valor)

    rut, nombre, ap_paterno, ap_materno, nacimiento, contacto, correo, clave = datos
    cliente = Cliente(limpiar_rut(rut), nombre, ap_paterno, ap_materno, nacimiento,
                      contacto, correo.lower(), Usuario.generar_hash(clave))
    if cliente.registrarse(bd):
        print("Registro exitoso. Ya puede iniciar sesión.")
    else:
        print("Ya existe un usuario con ese RUT o correo.")

def autenticar(bd, rut, clave):
    """Devuelve el usuario si las credenciales son válidas; si no, None."""
    usuario = bd.buscar_usuario(rut)
    largo_ok = len(clave.encode("utf-8")) <= 72
    if usuario is None or not largo_ok:
        Cliente("", "", "", "", "", "", "", HASH_SENUELO).iniciar_sesion("x")
        return None
    return usuario if usuario.iniciar_sesion(clave) else None


def iniciar_sesion(bd):
    print("\n--- Iniciar sesión ---")
    intentos = 0
    while intentos < 3:
        rut = limpiar_rut(input("RUT: "))
        clave = getpass.getpass("Contraseña: ")
        if rut == "" or clave == "":
            print("Todos los campos son obligatorios.")
        elif not rut_valido(rut):
            print("Formato de RUT inválido.")
        else:
            espera = bd.segundos_bloqueado(rut)
            if espera > 0:
                print(f"Cuenta bloqueada temporalmente. Espere {espera} segundos.")
                return None
            usuario = autenticar(bd, rut, clave)
            if usuario is not None:
                bd.limpiar_intentos(rut)
                return usuario
            bd.registrar_fallo(rut)
            print("Credenciales inválidas.")
        intentos += 1

    print("Demasiados intentos fallidos.")
    return None


# --------------------------------------------------------------- Menú Cliente
def cliente_consultar_paquetes(cliente, bd):
    paquetes = cliente.consultar_paquetes(bd)
    mostrar(paquetes, "No hay paquetes con cupos disponibles.")


def cliente_reservar(cliente, bd):
    lista_paquetes = cliente.consultar_paquetes(bd)
    if len(lista_paquetes) == 0:
        print("No hay paquetes con cupos disponibles.")
        return

    mostrar(lista_paquetes, "")
    while True:
        opcion_id = input("ID del paquete a reservar (0 para volver): ").strip()
        if opcion_id == "0":
            return
        if es_entero(opcion_id):
            paquete = bd.buscar_paquete(int(opcion_id))
            if paquete is not None and paquete.cupos_disponibles > 0:
                break
        print("ID inválido o paquete sin cupos.")

    print("\nRevise su reserva:")
    print(paquete.consultar_disponibilidad())
    confirmacion = input("¿Confirmar y solicitar reserva? (s/n): ").strip().lower()
    if confirmacion != "s":
        print("Reserva no realizada.")
        return

    reserva = cliente.realizar_reserva(bd, paquete)
    if reserva is None:
        print("Reserva rechazada: no quedan cupos disponibles.")
        return

    print("\n====== COMPROBANTE DE RESERVA ======")
    print(f"N° de reserva : {reserva.id_reserva}")
    print(f"Fecha         : {reserva.fecha_reserva}")
    print(f"Paquete       : {paquete.nombre}")
    print(f"Total         : {pesos(reserva.costo_total)}")
    print(f"Estado        : {reserva.estado.value}")
    print("====================================")


def cliente_cancelar(cliente, bd):
    historial = cliente.consultar_historial(bd)
    mostrar(historial, "No tiene reservas.")
    if len(historial) == 0:
        return

    id_reserva = pedir("N° de reserva a cancelar (0 para volver): ", es_entero, "N° inválido.")
    if id_reserva == "0":
        return

    if cliente.cancelar_reserva(bd, int(id_reserva)):
        print("Reserva cancelada.")
    else:
        print("No se pudo cancelar: no existe, no es suya o ya estaba cancelada.")


def cliente_historial(cliente, bd):
    historial = cliente.consultar_historial(bd)
    mostrar(historial, "Aún no tiene reservas.")


def menu_cliente(cliente, bd):
    while True:
        print(f"\n--- Menú Cliente ({cliente.nombre}) ---")
        print("1. Consultar paquetes disponibles")
        print("2. Reservar paquete")
        print("3. Cancelar reserva")
        print("4. Historial de reservas")
        print("0. Cerrar sesión")
        opcion = input("Opción: ").strip()

        if opcion == "0":
            break
        elif opcion == "1":
            cliente_consultar_paquetes(cliente, bd)
        elif opcion == "2":
            cliente_reservar(cliente, bd)
        elif opcion == "3":
            cliente_cancelar(cliente, bd)
        elif opcion == "4":
            cliente_historial(cliente, bd)
        else:
            print("Opción inválida.")


# ------------------------------------------------------------ Menú Administrador
def elegir_destino(bd, admin):
    destinos = admin.listar_destinos(bd)
    mostrar(destinos, "No hay destinos registrados.")
    if len(destinos) == 0:
        return None
    id_destino = pedir("ID del destino (0 para volver): ", es_entero, "ID inválido.")
    if id_destino == "0":
        return None
    destino = bd.buscar_destino(int(id_destino))
    if destino is None:
        print("No existe un destino con ese ID.")
    return destino


def admin_registrar_destino(admin, bd):
    nombre = pedir("Nombre: ", texto_valido, "Texto inválido (1 a 100 caracteres).")
    ubicacion = pedir("Ubicación: ", texto_valido, "Texto inválido (1 a 100 caracteres).")
    descripcion = pedir("Descripción: ", texto_valido, "Texto inválido (1 a 100 caracteres).")
    costo = int(pedir("Costo (CLP): ", entero_positivo, "Ingrese un monto entero mayor a 0."))
    destino = admin.registrar_destino(bd, nombre, ubicacion, descripcion, costo)
    print(f"Destino registrado con ID {destino.id_destino}.")


def admin_modificar_destino(admin, bd):
    destino = elegir_destino(bd, admin)
    if destino is None:
        return
    print("Presione Enter para conservar el valor actual.")
    nombre = pedir(f"Nombre [{destino.nombre}]: ", texto_valido, "Texto inválido.", destino.nombre)
    ubicacion = pedir(f"Ubicación [{destino.ubicacion}]: ", texto_valido, "Texto inválido.", destino.ubicacion)
    descripcion = pedir(f"Descripción [{destino.descripcion}]: ", texto_valido, "Texto inválido.", destino.descripcion)
    costo = int(pedir(f"Costo [{destino.costo}]: ", entero_positivo, "Monto inválido.", destino.costo))
    admin.modificar_destino(bd, destino, nombre, ubicacion, descripcion, costo)
    print("Destino actualizado.")


def admin_eliminar_destino(admin, bd):
    destino = elegir_destino(bd, admin)
    if destino is None:
        return
    if admin.eliminar_destino(bd, destino.id_destino):
        print("Destino eliminado.")
    else:
        print("No se puede eliminar: el destino pertenece a un paquete.")


def admin_listar_destinos(admin, bd):
    mostrar(admin.listar_destinos(bd), "No hay destinos registrados.")


def admin_crear_paquete(admin, bd):
    lista_destinos = admin.listar_destinos(bd)
    if len(lista_destinos) == 0:
        print("Primero debe registrar destinos.")
        return

    mostrar(lista_destinos, "")
    while True:
        entrada = input("IDs de los destinos separados por coma (ej. 1,2): ")
        partes = entrada.split(",")
        destinos_elegidos = []
        ids_vistos = []
        valido = True

        for texto_id in partes:
            limpio = texto_id.strip()
            if not es_entero(limpio):
                valido = False
                break
            id_num = int(limpio)
            destino = bd.buscar_destino(id_num)
            if destino is None:
                valido = False
                break
            if id_num not in ids_vistos:
                ids_vistos.append(id_num)
                destinos_elegidos.append(destino)

        if valido and len(destinos_elegidos) > 0:
            break
        print("Hay IDs inválidos. Intente nuevamente.")

    nombre = pedir("Nombre del paquete: ", texto_valido, "Texto inválido.")
    inicio = pedir("Fecha de inicio (AAAA-MM-DD): ", fecha_futura,
                   "Fecha inválida o anterior a hoy.")

    while True:
        fin = pedir("Fecha de término (AAAA-MM-DD): ", fecha_valida, "Fecha inválida.")
        if fin >= inicio:
            break
        print("La fecha de término no puede ser anterior al inicio.")

    cupos = int(pedir("Cupos: ", entero_positivo, "Ingrese un número entero mayor a 0."))

    calculado = sum(destino.costo for destino in destinos_elegidos)
    print(f"Costo calculado según destinos: {pesos(calculado)}")
    while True:
        costo_txt = input("Costo en CLP (Enter para usar el calculado): ").strip()
        if costo_txt == "":
            costo_final = None
            break
        elif entero_positivo(costo_txt):
            costo_final = int(costo_txt)
            break
        print("Monto inválido.")

    paquete = admin.crear_paquete(bd, nombre, inicio, fin, cupos, destinos_elegidos, costo_final)
    print(f"Paquete creado con ID {paquete.id_paquete}. Costo: {pesos(paquete.costo)}")


def elegir_paquete(bd):
    paquetes = bd.listar_paquetes()
    mostrar(paquetes, "No hay paquetes registrados.")
    if len(paquetes) == 0:
        return None
    id_paquete = pedir("ID del paquete (0 para volver): ", es_entero, "ID inválido.")
    if id_paquete == "0":
        return None
    paquete = bd.buscar_paquete(int(id_paquete))
    if paquete is None:
        print("No existe un paquete con ese ID.")
    return paquete


def admin_modificar_paquete(admin, bd):
    paquete = elegir_paquete(bd)
    if paquete is None:
        return
    print("Presione Enter para conservar el valor actual.")
    inicio = pedir(f"Fecha de inicio [{paquete.fecha_inicio}]: ", fecha_valida,
                   "Fecha inválida.", paquete.fecha_inicio)

    while True:
        fin = pedir(f"Fecha de término [{paquete.fecha_fin}]: ", fecha_valida,
                    "Fecha inválida.", paquete.fecha_fin)
        if fin >= inicio:
            break
        print("La fecha de término no puede ser anterior al inicio.")

    cupos = int(pedir(f"Cupos [{paquete.cupos_disponibles}]: ", entero_no_negativo,
                      "Número inválido.", paquete.cupos_disponibles))
    costo = int(pedir(f"Costo [{paquete.costo}]: ", entero_positivo,
                      "Monto inválido.", paquete.costo))
    admin.modificar_paquete(bd, paquete, inicio, fin, cupos, costo)
    print("Paquete actualizado.")


def admin_disponibilidad(bd):
    mostrar(bd.listar_paquetes(), "No hay paquetes registrados.")


def admin_reservas(admin, bd):
    mostrar(admin.consultar_reservas(bd), "No hay reservas registradas.")


def admin_usuarios(admin, bd):
    mostrar(admin.gestionar_usuarios(bd), "No hay usuarios.")
    rut = limpiar_rut(input("RUT a eliminar (Enter para volver): "))
    if rut == "":
        return
    if admin.eliminar_usuario(bd, rut):
        print("Usuario eliminado.")
    else:
        print("No se pudo eliminar: no existe, es su propia cuenta o tiene reservas.")


def menu_admin(admin, bd):
    if admin.rol != "ADMINISTRADOR" or not admin.sesion_activa:
        print("Acceso denegado.")
        return

    while True:
        print(f"\n--- Menú Administrador ({admin.nombre}) ---")
        print("1. Registrar destino")
        print("2. Modificar destino")
        print("3. Eliminar destino")
        print("4. Listar destinos")
        print("5. Crear paquete")
        print("6. Modificar paquete")
        print("7. Consultar disponibilidad de paquetes")
        print("8. Consultar reservas")
        print("9. Gestionar usuarios")
        print("0. Cerrar sesión")
        opcion = input("Opción: ").strip()

        if opcion == "0":
            break
        elif opcion == "1":
            admin_registrar_destino(admin, bd)
        elif opcion == "2":
            admin_modificar_destino(admin, bd)
        elif opcion == "3":
            admin_eliminar_destino(admin, bd)
        elif opcion == "4":
            admin_listar_destinos(admin, bd)
        elif opcion == "5":
            admin_crear_paquete(admin, bd)
        elif opcion == "6":
            admin_modificar_paquete(admin, bd)
        elif opcion == "7":
            admin_disponibilidad(bd)
        elif opcion == "8":
            admin_reservas(admin, bd)
        elif opcion == "9":
            admin_usuarios(admin, bd)
        else:
            print("Opción inválida.")


# ------------------------------------------------------------------ Datos de prueba
def cargar_datos_prueba(bd):
    """Si la base está vacía, crea usuarios y datos ficticios para probar."""
    if len(bd.listar_usuarios()) > 0:
        return

    hash_admin = Usuario.generar_hash("Admin1234")
    hash_cliente = Usuario.generar_hash("Cliente1234")
    admin = Administrador("11111111-1", "Ana", "Pérez", "Soto", "1990-05-10",
                          "912345678", "admin@viajesaventura.cl", hash_admin)
    cliente = Cliente("12345678-5", "Luis", "Rojas", "Díaz", "1995-03-22",
                      "987654321", "luis@correo.cl", hash_cliente)
    bd.guardar_usuario(admin)
    bd.guardar_usuario(cliente)

    d1 = admin.registrar_destino(bd, "Torres del Paine", "Magallanes", "Trekking W", 250000)
    d2 = admin.registrar_destino(bd, "San Pedro de Atacama", "Antofagasta", "Desierto y géiseres", 180000)
    d3 = admin.registrar_destino(bd, "Pucón", "La Araucanía", "Volcán y termas", 150000)
    admin.crear_paquete(bd, "Norte y Sur Aventura", "2027-01-10", "2027-01-20", 2, [d2, d3])
    admin.crear_paquete(bd, "Patagonia Total", "2027-02-01", "2027-02-10", 5, [d1])
    print("Datos de prueba cargados:")
    print("  Administrador -> RUT 11111111-1 | contraseña Admin1234")
    print("  Cliente       -> RUT 12345678-5 | contraseña Cliente1234")


# ------------------------------------------------------------------------- Main
def main():
    bd = BaseDatos()
    cargar_datos_prueba(bd)
    while True:
        print("\n===== VIAJES AVENTURA =====")
        print("1. Iniciar sesión")
        print("2. Registrarse como cliente")
        print("0. Salir")
        opcion = input("Opción: ").strip()

        if opcion == "1":
            usuario = iniciar_sesion(bd)
            if usuario is not None:
                if usuario.rol == "ADMINISTRADOR":
                    menu_admin(usuario, bd)
                else:
                    menu_cliente(usuario, bd)
                usuario.cerrar_sesion()
        elif opcion == "2":
            registrar_cliente(bd)
        elif opcion == "0":
            break
        else:
            print("Opción inválida.")

    bd.cerrar()
    print("Hasta pronto.")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nPrograma interrumpido.")