"""Persistencia de datos en SQLite con consultas parametrizadas."""
import sqlite3
import time
from contextlib import contextmanager
from modelos import (Administrador, Cliente, Destino, EstadoReserva,
                     PaqueteTuristico, Reserva)

MAX_INTENTOS = 3
SEGUNDOS_BLOQUEO = 300


class BaseDatos:
    def __init__(self, ruta="viajes_aventura.db"):
        self.con = sqlite3.connect(ruta)
        self.con.row_factory = sqlite3.Row
        self.con.execute("PRAGMA foreign_keys = ON")
        self._en_transaccion = False
        self.crear_tablas()

    def crear_tablas(self):
        cursor = self.con.cursor()
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS usuario (
            rut TEXT PRIMARY KEY,
            nombre TEXT NOT NULL,
            apellido_paterno TEXT NOT NULL,
            apellido_materno TEXT NOT NULL,
            fecha_nacimiento TEXT NOT NULL,
            num_contacto TEXT NOT NULL,
            correo TEXT NOT NULL UNIQUE,
            contrasena_hash TEXT NOT NULL,
            rol TEXT NOT NULL
        )
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS destino (
            id_destino INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            ubicacion TEXT NOT NULL,
            descripcion TEXT NOT NULL,
            costo INTEGER NOT NULL
        )
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS paquete (
            id_paquete INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            fecha_inicio TEXT NOT NULL,
            fecha_fin TEXT NOT NULL,
            costo INTEGER NOT NULL,
            cupos_disponibles INTEGER NOT NULL CHECK (cupos_disponibles >= 0)
        )
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS paquete_destino (
            id_paquete INTEGER NOT NULL REFERENCES paquete(id_paquete),
            id_destino INTEGER NOT NULL REFERENCES destino(id_destino),
            PRIMARY KEY (id_paquete, id_destino)
        )
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS reserva (
            id_reserva INTEGER PRIMARY KEY AUTOINCREMENT,
            rut_cliente TEXT NOT NULL REFERENCES usuario(rut),
            id_paquete INTEGER NOT NULL REFERENCES paquete(id_paquete),
            fecha_reserva TEXT NOT NULL,
            costo_total INTEGER NOT NULL,
            estado TEXT NOT NULL
                CHECK (estado IN ('PENDIENTE', 'CONFIRMADA', 'CANCELADA'))
        )
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS intento_login (
            rut TEXT PRIMARY KEY,
            intentos INTEGER NOT NULL,
            bloqueado_hasta REAL NOT NULL
        )
        """)
        self.con.commit()

    def cerrar(self):
        self.con.close()

    @contextmanager
    def transaccion(self):
        """Agrupa varias escrituras: se guardan todas o ninguna."""
        self._en_transaccion = True
        try:
            yield
            self.con.commit()
        except Exception:
            self.con.rollback()
            raise
        finally:
            self._en_transaccion = False

    def _guardar(self):
        if not self._en_transaccion:
            self.con.commit()

    # ------------------------------------------------- Bloqueo por intentos
    def segundos_bloqueado(self, rut):
        fila = self.con.execute("SELECT bloqueado_hasta FROM intento_login WHERE rut = ?",
                                (rut,)).fetchone()
        if fila is None:
            return 0
        return max(0, int(fila["bloqueado_hasta"] - time.time()))

    def registrar_fallo(self, rut):
        fila = self.con.execute("SELECT intentos FROM intento_login WHERE rut = ?",
                                (rut,)).fetchone()
        intentos = 1 if fila is None else fila["intentos"] + 1
        hasta = 0
        if intentos >= MAX_INTENTOS:
            intentos = 0
            hasta = time.time() + SEGUNDOS_BLOQUEO
        self.con.execute("INSERT OR REPLACE INTO intento_login VALUES (?, ?, ?)",
                         (rut, intentos, hasta))
        self._guardar()

    def limpiar_intentos(self, rut):
        self.con.execute("DELETE FROM intento_login WHERE rut = ?", (rut,))
        self._guardar()

    # ------------------------------------------------------------ Usuarios
    def guardar_usuario(self, u):
        try:
            self.con.execute(
                "INSERT INTO usuario VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (u.rut, u.nombre, u.apellido_paterno, u.apellido_materno,
                 u.fecha_nacimiento, u.num_contacto, u.correo,
                 u.contrasena_hash, u.rol)
            )
            self.con.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    def _crear_usuario(self, fila):
        clase = Administrador if fila["rol"] == "ADMINISTRADOR" else Cliente
        return clase(fila["rut"], fila["nombre"], fila["apellido_paterno"],
                     fila["apellido_materno"], fila["fecha_nacimiento"],
                     fila["num_contacto"], fila["correo"], fila["contrasena_hash"])

    def buscar_usuario(self, rut):
        fila = self.con.execute("SELECT * FROM usuario WHERE rut = ?", (rut,)).fetchone()
        if fila:
            return self._crear_usuario(fila)
        return None

    def listar_usuarios(self):
        filas = self.con.execute("SELECT * FROM usuario ORDER BY rol, nombre").fetchall()
        usuarios = []
        for fila in filas:
            usuarios.append(self._crear_usuario(fila))
        return usuarios

    def eliminar_usuario(self, rut):
        try:
            cursor = self.con.execute("DELETE FROM usuario WHERE rut = ?", (rut,))
            self.con.commit()
            return cursor.rowcount > 0
        except sqlite3.IntegrityError:
            return False

    # ------------------------------------------------------------ Destinos
    def guardar_destino(self, d):
        cursor = self.con.execute(
            "INSERT INTO destino (nombre, ubicacion, descripcion, costo) VALUES (?, ?, ?, ?)",
            (d.nombre, d.ubicacion, d.descripcion, d.costo)
        )
        self.con.commit()
        d.id_destino = cursor.lastrowid

    def _crear_destino(self, fila):
        return Destino(fila["id_destino"], fila["nombre"], fila["ubicacion"],
                       fila["descripcion"], fila["costo"])

    def buscar_destino(self, id_destino):
        fila = self.con.execute("SELECT * FROM destino WHERE id_destino = ?",
                                (id_destino,)).fetchone()
        if fila:
            return self._crear_destino(fila)
        return None

    def listar_destinos(self):
        filas = self.con.execute("SELECT * FROM destino ORDER BY id_destino").fetchall()
        destinos = []
        for fila in filas:
            destinos.append(self._crear_destino(fila))
        return destinos

    def actualizar_destino(self, d):
        self.con.execute(
            "UPDATE destino SET nombre = ?, ubicacion = ?, descripcion = ?, costo = ? "
            "WHERE id_destino = ?",
            (d.nombre, d.ubicacion, d.descripcion, d.costo, d.id_destino)
        )
        self.con.commit()

    def eliminar_destino(self, id_destino):
        try:
            cursor = self.con.execute("DELETE FROM destino WHERE id_destino = ?",
                                      (id_destino,))
            self.con.commit()
            return cursor.rowcount > 0
        except sqlite3.IntegrityError:
            return False

    # ------------------------------------------------------------ Paquetes
    def guardar_paquete(self, p):
        with self.transaccion():
            self._insertar_paquete(p)

    def _insertar_paquete(self, p):
        cursor = self.con.execute(
            "INSERT INTO paquete (nombre, fecha_inicio, fecha_fin, costo, cupos_disponibles) "
            "VALUES (?, ?, ?, ?, ?)",
            (p.nombre, p.fecha_inicio, p.fecha_fin, p.costo, p.cupos_disponibles)
        )
        p.id_paquete = cursor.lastrowid
        for d in p.destinos:
            self.con.execute("INSERT INTO paquete_destino VALUES (?, ?)",
                             (p.id_paquete, d.id_destino))

    def _crear_paquete(self, fila):
        filas_destinos = self.con.execute(
            "SELECT d.* FROM destino d JOIN paquete_destino pd "
            "ON d.id_destino = pd.id_destino WHERE pd.id_paquete = ?",
            (fila["id_paquete"],)
        ).fetchall()
        destinos = []
        for f_dest in filas_destinos:
            destinos.append(self._crear_destino(f_dest))
        return PaqueteTuristico(fila["id_paquete"], fila["nombre"], fila["fecha_inicio"],
                                fila["fecha_fin"], fila["costo"], fila["cupos_disponibles"],
                                destinos)

    def buscar_paquete(self, id_paquete):
        fila = self.con.execute("SELECT * FROM paquete WHERE id_paquete = ?",
                                (id_paquete,)).fetchone()
        if fila:
            return self._crear_paquete(fila)
        return None

    def listar_paquetes(self):
        filas = self.con.execute("SELECT * FROM paquete ORDER BY id_paquete").fetchall()
        paquetes = []
        for fila in filas:
            paquetes.append(self._crear_paquete(fila))
        return paquetes

    def actualizar_paquete(self, p):
        self.con.execute(
            "UPDATE paquete SET fecha_inicio = ?, fecha_fin = ?, costo = ?, "
            "cupos_disponibles = ? WHERE id_paquete = ?",
            (p.fecha_inicio, p.fecha_fin, p.costo, p.cupos_disponibles, p.id_paquete)
        )
        self.con.commit()

    def tomar_cupo(self, id_paquete):
        cursor = self.con.execute(
            "UPDATE paquete SET cupos_disponibles = cupos_disponibles - 1 "
            "WHERE id_paquete = ? AND cupos_disponibles > 0", (id_paquete,))
        self._guardar()
        return cursor.rowcount == 1

    def liberar_cupo(self, id_paquete):
        self.con.execute("UPDATE paquete SET cupos_disponibles = cupos_disponibles + 1 "
                         "WHERE id_paquete = ?", (id_paquete,))
        self._guardar()

    # ------------------------------------------------------------ Reservas
    def guardar_reserva(self, r):
        cursor = self.con.execute(
            "INSERT INTO reserva (rut_cliente, id_paquete, fecha_reserva, costo_total, estado) "
            "VALUES (?, ?, ?, ?, ?)",
            (r.rut_cliente, r.id_paquete, r.fecha_reserva, r.costo_total, r.estado.value)
        )
        self._guardar()
        r.id_reserva = cursor.lastrowid

    def _crear_reserva(self, fila):
        return Reserva(fila["id_reserva"], fila["fecha_reserva"], fila["costo_total"],
                       EstadoReserva(fila["estado"]), fila["rut_cliente"],
                       fila["id_paquete"])

    def buscar_reserva(self, id_reserva):
        fila = self.con.execute("SELECT * FROM reserva WHERE id_reserva = ?",
                                (id_reserva,)).fetchone()
        if fila:
            return self._crear_reserva(fila)
        return None

    def listar_reservas(self):
        filas = self.con.execute("SELECT * FROM reserva ORDER BY id_reserva").fetchall()
        reservas = []
        for fila in filas:
            reservas.append(self._crear_reserva(fila))
        return reservas

    def reservas_de_cliente(self, rut):
        filas = self.con.execute(
            "SELECT * FROM reserva WHERE rut_cliente = ? ORDER BY id_reserva",
            (rut,)
        ).fetchall()
        reservas = []
        for fila in filas:
            reservas.append(self._crear_reserva(fila))
        return reservas

    def actualizar_estado_reserva(self, r):
        cursor = self.con.execute(
            "UPDATE reserva SET estado = ? WHERE id_reserva = ? AND estado <> ?",
            (r.estado.value, r.id_reserva, r.estado.value))
        self._guardar()
        return cursor.rowcount == 1
