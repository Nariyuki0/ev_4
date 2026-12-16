"""Clases del dominio basadas en el diagrama de clases UML."""
from abc import ABC, abstractmethod
from datetime import date
from enum import Enum
import bcrypt
import validaciones as val


def pesos(monto):
    return "$" + f"{monto:,}".replace(",", ".")


class EstadoReserva(Enum):
    PENDIENTE = "PENDIENTE"
    CONFIRMADA = "CONFIRMADA"
    CANCELADA = "CANCELADA"


# ---------------------------------------------------------------- Usuarios
class Usuario(ABC):
    """Clase abstracta base: define la estructura común e impide instanciar
    un usuario genérico sin un rol específico."""

    def __init__(self, rut, nombre, apellido_paterno, apellido_materno,
                 fecha_nacimiento, num_contacto, correo, contrasena_hash):
        self.__rut = rut
        self.__nombre = nombre
        self.__apellido_paterno = apellido_paterno
        self.__apellido_materno = apellido_materno
        self.__fecha_nacimiento = fecha_nacimiento
        self.__num_contacto = num_contacto
        self.__correo = correo
        self.__contrasena_hash = contrasena_hash
        self.__sesion_activa = False

    @property
    def rut(self):
        return self.__rut

    @property
    def nombre(self):
        return self.__nombre

    @property
    def apellido_paterno(self):
        return self.__apellido_paterno

    @property
    def apellido_materno(self):
        return self.__apellido_materno

    @property
    def fecha_nacimiento(self):
        return self.__fecha_nacimiento

    @property
    def num_contacto(self):
        return self.__num_contacto

    @property
    def correo(self):
        return self.__correo

    @property
    def contrasena_hash(self):
        return self.__contrasena_hash

    @property
    @abstractmethod
    def rol(self):
        """Método abstracto: cada subclase define su propio rol (polimorfismo)."""
        pass

    @property
    def sesion_activa(self):
        return self.__sesion_activa

    @staticmethod
    def generar_hash(contrasena):
        """Encripta la contraseña usando bcrypt (librería oficial)."""
        sal = bcrypt.gensalt()
        hashed = bcrypt.hashpw(contrasena.encode("utf-8"), sal)
        return hashed.decode("utf-8")

    def iniciar_sesion(self, contrasena):
        es_valida = bcrypt.checkpw(
            contrasena.encode("utf-8"),
            self.__contrasena_hash.encode("utf-8")
        )
        self.__sesion_activa = es_valida
        return self.__sesion_activa

    def cerrar_sesion(self):
        self.__sesion_activa = False

    def __str__(self):
        return (f"{self.rut} | {self.nombre} {self.apellido_paterno} "
                f"| {self.correo} | {self.rol}")


class Cliente(Usuario):
    def __init__(self, rut, nombre, apellido_paterno, apellido_materno,
                 fecha_nacimiento, num_contacto, correo, contrasena_hash):
        super().__init__(rut, nombre, apellido_paterno, apellido_materno,
                         fecha_nacimiento, num_contacto, correo,
                         contrasena_hash)

    @property
    def rol(self):
        return "CLIENTE"

    def registrarse(self, bd):
        return bd.guardar_usuario(self)

    def consultar_paquetes(self, bd):
        disponibles = []
        for paquete in bd.listar_paquetes():
            if paquete.cupos_disponibles > 0:
                disponibles.append(paquete)
        return disponibles

    def realizar_reserva(self, bd, paquete):
        # Descuento atómico en la BD: evita sobrevender el último cupo
        with bd.transaccion():
            if not bd.tomar_cupo(paquete.id_paquete):
                return None

            hoy = date.today().isoformat()
            reserva = Reserva(None, hoy, paquete.costo, EstadoReserva.PENDIENTE,
                              self.rut, paquete.id_paquete)
            reserva.guardar_en_bd(bd)
            reserva.confirmar(bd)

        paquete.cupos_disponibles = paquete.cupos_disponibles - 1
        return reserva

    def cancelar_reserva(self, bd, id_reserva):
        reserva = bd.buscar_reserva(id_reserva)
        if reserva is None:
            return False
        if reserva.rut_cliente != self.rut:
            return False

        with bd.transaccion():
            if not reserva.cancelar(bd):
                return False
            bd.liberar_cupo(reserva.id_paquete)
        return True

    def consultar_historial(self, bd):
        return bd.reservas_de_cliente(self.rut)


class Administrador(Usuario):
    def __init__(self, rut, nombre, apellido_paterno, apellido_materno,
                 fecha_nacimiento, num_contacto, correo, contrasena_hash):
        super().__init__(rut, nombre, apellido_paterno, apellido_materno,
                         fecha_nacimiento, num_contacto, correo,
                         contrasena_hash)

    @property
    def rol(self):
        return "ADMINISTRADOR"

    # --- Destinos
    def registrar_destino(self, bd, nombre, ubicacion, descripcion, costo):
        destino = Destino(None, nombre, ubicacion, descripcion, costo)
        bd.guardar_destino(destino)
        return destino

    def modificar_destino(self, bd, destino, nombre, ubicacion, descripcion, costo):
        destino.nombre = nombre
        destino.ubicacion = ubicacion
        destino.descripcion = descripcion
        destino.costo = costo
        bd.actualizar_destino(destino)

    def eliminar_destino(self, bd, id_destino):
        return bd.eliminar_destino(id_destino)

    def listar_destinos(self, bd):
        return bd.listar_destinos()

    # --- Paquetes
    def crear_paquete(self, bd, nombre, fecha_inicio, fecha_fin, cupos, destinos, costo=None):
        paquete = PaqueteTuristico(None, nombre, fecha_inicio, fecha_fin,
                                   costo, cupos, destinos)
        bd.guardar_paquete(paquete)
        return paquete

    def modificar_paquete(self, bd, paquete, fecha_inicio, fecha_fin, cupos, costo):
        paquete.fecha_inicio = fecha_inicio
        paquete.fecha_fin = fecha_fin
        paquete.cupos_disponibles = cupos
        paquete.costo = costo
        bd.actualizar_paquete(paquete)

    # --- Reservas y usuarios
    def consultar_reservas(self, bd):
        return bd.listar_reservas()

    def gestionar_usuarios(self, bd):
        return bd.listar_usuarios()

    def eliminar_usuario(self, bd, rut):
        if rut == self.rut:
            return False
        return bd.eliminar_usuario(rut)


# ----------------------------------------------------------------- Destino
class Destino:
    def __init__(self, id_destino, nombre, ubicacion, descripcion, costo):
        self.__id_destino = id_destino
        self.__nombre = nombre
        self.__ubicacion = ubicacion
        self.__descripcion = descripcion
        self.__costo = costo

    @property
    def id_destino(self):
        return self.__id_destino

    @id_destino.setter
    def id_destino(self, valor):
        self.__id_destino = valor

    @property
    def nombre(self):
        return self.__nombre

    @nombre.setter
    def nombre(self, valor):
        if val.texto_valido(valor):
            self.__nombre = valor

    @property
    def ubicacion(self):
        return self.__ubicacion

    @ubicacion.setter
    def ubicacion(self, valor):
        if val.texto_valido(valor):
            self.__ubicacion = valor

    @property
    def descripcion(self):
        return self.__descripcion

    @descripcion.setter
    def descripcion(self, valor):
        if val.texto_valido(valor):
            self.__descripcion = valor

    @property
    def costo(self):
        return self.__costo

    @costo.setter
    def costo(self, valor):
        if isinstance(valor, int) and valor > 0:
            self.__costo = valor

    def __str__(self):
        return (f"[{self.id_destino}] {self.nombre} - {self.ubicacion} - "
                f"{pesos(self.costo)}\n      {self.descripcion}")


# -------------------------------------------------------- PaqueteTuristico
class PaqueteTuristico:
    def __init__(self, id_paquete, nombre, fecha_inicio, fecha_fin,
                 costo, cupos_disponibles, destinos):
        self.__id_paquete = id_paquete
        self.__nombre = nombre
        self.__fecha_inicio = fecha_inicio
        self.__fecha_fin = fecha_fin
        self.__cupos_disponibles = cupos_disponibles
        self.__destinos = destinos
        if costo is not None:
            self.__costo = costo
        else:
            self.__costo = self.calcular_costo()

    @property
    def id_paquete(self):
        return self.__id_paquete

    @id_paquete.setter
    def id_paquete(self, valor):
        self.__id_paquete = valor

    @property
    def nombre(self):
        return self.__nombre

    @property
    def destinos(self):
        return self.__destinos

    @property
    def fecha_inicio(self):
        return self.__fecha_inicio

    @fecha_inicio.setter
    def fecha_inicio(self, valor):
        if val.fecha_valida(valor):
            self.__fecha_inicio = valor

    @property
    def fecha_fin(self):
        return self.__fecha_fin

    @fecha_fin.setter
    def fecha_fin(self, valor):
        if val.fecha_valida(valor):
            self.__fecha_fin = valor

    @property
    def costo(self):
        return self.__costo

    @costo.setter
    def costo(self, valor):
        if isinstance(valor, int) and valor > 0:
            self.__costo = valor

    @property
    def cupos_disponibles(self):
        return self.__cupos_disponibles

    @cupos_disponibles.setter
    def cupos_disponibles(self, valor):
        if isinstance(valor, int) and valor >= 0:
            self.__cupos_disponibles = valor

    def calcular_costo(self):
        total = 0
        for destino in self.__destinos:
            total += destino.costo
        return total

    def consultar_disponibilidad(self):
        nombres_destinos = []
        for destino in self.__destinos:
            nombres_destinos.append(destino.nombre)
        texto_destinos = ", ".join(nombres_destinos)

        return (f"[{self.id_paquete}] {self.nombre} | {self.fecha_inicio} a "
                f"{self.fecha_fin} | {pesos(self.costo)} | "
                f"Cupos: {self.cupos_disponibles}\n      Destinos: {texto_destinos}")

    def __str__(self):
        return self.consultar_disponibilidad()


# ----------------------------------------------------------------- Reserva
class Reserva:
    def __init__(self, id_reserva, fecha_reserva, costo_total, estado,
                 rut_cliente, id_paquete):
        self.__id_reserva = id_reserva
        self.__fecha_reserva = fecha_reserva
        self.__costo_total = costo_total
        self.__estado = estado
        self.__rut_cliente = rut_cliente
        self.__id_paquete = id_paquete

    @property
    def id_reserva(self):
        return self.__id_reserva

    @id_reserva.setter
    def id_reserva(self, valor):
        self.__id_reserva = valor

    @property
    def fecha_reserva(self):
        return self.__fecha_reserva

    @property
    def costo_total(self):
        return self.__costo_total

    @property
    def estado(self):
        return self.__estado

    @property
    def rut_cliente(self):
        return self.__rut_cliente

    @property
    def id_paquete(self):
        return self.__id_paquete

    def confirmar(self, bd):
        self.__estado = EstadoReserva.CONFIRMADA
        return bd.actualizar_estado_reserva(self)

    def cancelar(self, bd):
        self.__estado = EstadoReserva.CANCELADA
        return bd.actualizar_estado_reserva(self)

    def guardar_en_bd(self, bd):
        bd.guardar_reserva(self)

    def __str__(self):
        return (f"Reserva #{self.id_reserva} | cliente {self.rut_cliente} | "
                f"paquete {self.id_paquete} | {self.fecha_reserva} | "
                f"{pesos(self.costo_total)} | {self.estado.value}")