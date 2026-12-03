import sys
import time
from pathlib import Path
import mysql.connector
from mysql.connector import Error

from utilidades import verificar_password

try:
    from config import DB_CONFIG
except ImportError:
    print(
        "Error: no se encontro config.py.\n"
        "Copia config.example.py como config.py y configura tus datos de MySQL antes de continuar."
    )
    sys.exit(1)

CONEXION_TIMEOUT = 10
_BASE_DIR = Path(__file__).resolve().parent


def obtener_conexion():
    """Crea una conexion MySQL local o remota usando DB_CONFIG."""
    params = {
        "host": DB_CONFIG["host"],
        "port": int(DB_CONFIG.get("port", 3306)),
        "user": DB_CONFIG["user"],
        "password": DB_CONFIG["password"],
        "database": DB_CONFIG["database"],
        "connection_timeout": int(DB_CONFIG.get("connection_timeout", CONEXION_TIMEOUT)),
    }
    ssl_ca = str(DB_CONFIG.get("ssl_ca") or "").strip()
    if ssl_ca:
        ruta_ca = Path(ssl_ca)
        if not ruta_ca.is_absolute():
            ruta_ca = _BASE_DIR / ruta_ca
        params["ssl_ca"] = str(ruta_ca)
        params["ssl_disabled"] = False
    return mysql.connector.connect(**params)


# Tablas desde las que se permite eliminar y el nombre de su llave primaria.
# El nombre de tabla NO viaja como parametro (MySQL no lo permite), por eso se valida contra esta lista.
TABLAS_ELIMINABLES = {
    "practicas": "id_practica",
    "articulos": "id_articulo",
    "horario_clases": "id_horario",
    "incidencias": "id_incidencia",
    "residentes_control": "id_residente",
    "usuarios": "id_usuario",
}

# Sentencia que deja el estado del articulo acorde a su existencia (tabla: articulos)
SQL_AJUSTAR_ESTADO = (
    "UPDATE articulos SET estado = CASE "
    "WHEN cantidad = 0 AND estado IN ('Bueno', 'Regular') THEN 'Agotado' "
    "WHEN cantidad > 0 AND estado = 'Agotado' THEN 'Bueno' "
    "ELSE estado END "
)

# Hora en formato HH:MM (el formato %H:%i chocaria con los %s de los parametros)
def _hora(columna):
    return f"SUBSTR(CAST({columna} AS CHAR), 1, 5)"


# SELECT que devuelve las columnas de inventario con los mismos alias que el codigo de UI espera.
# Incluye JOIN a categorias (nombre de categoria) y LEFT JOIN a reactivos (fecha_caducidad).
_SQL_INV_BASE = (
    "SELECT a.id_articulo AS id_inventario, a.nombre, c.nombre AS categoria, "
    "a.cantidad, a.estado, r.fecha_caducidad, a.observaciones "
    "FROM articulos a "
    "JOIN categorias c ON c.id_categoria = a.id_categoria "
    "LEFT JOIN reactivos r ON r.id_articulo = a.id_articulo "
)


class ConexionBD:
    """Centraliza el acceso a MySQL. Cada metodo abre su conexion, ejecuta
    el SQL y la cierra, asi no queda ninguna conexion colgada.
    Si algo falla, el mensaje legible queda en self.ultimo_error."""

    def __init__(self):
        self.config = dict(DB_CONFIG)
        self.ultimo_error = ""
        self.ultimo_id = None   # id autogenerado por el ultimo INSERT
        self._id_usuario_app = None   # para la variable de auditoria de MySQL
        self._conn = None
        self._ultimo_check_estados = 0

    # Base: conexion, consultas, escrituras y transacciones

    def conectar(self):
        """Mantiene una conexion viva y reutilizable."""
        if self._conn is not None:
            try:
                self._conn.ping(reconnect=True, attempts=2, delay=1)
                if self._conn.is_connected():
                    return self._conn
            except Exception:
                self._conn = None
        self._conn = obtener_conexion()
        try:
            cur = self._conn.cursor()
            cur.execute("SET time_zone = '-06:00'")
            cur.close()
        except Exception:
            pass
        return self._conn

    def _set_usuario_app(self, cursor):
        """Establece @usuario_app para los triggers de auditoria."""
        if self._id_usuario_app is not None:
            cursor.execute("SET @usuario_app = %s", (self._id_usuario_app,))

    def _traducir_error(self, e):
        """Convierte errores de MySQL o de red en mensajes entendibles para la interfaz."""
        if not isinstance(e, Error):
            return f"No se pudo conectar con MySQL (tiempo agotado o configuracion invalida): {e}"
        if e.errno == 1451:
            return "No se puede eliminar: el registro tiene informacion relacionada (historial, practicas, etc.)."
        if e.errno == 1452:
            return "El registro relacionado ya no existe."
        if e.errno == 1062:
            return "Ya existe un registro con esos datos."
        if e.errno in (3819, 4025):
            return "Un valor no cumple las reglas de la base de datos (por ejemplo, cantidad negativa)."
        if e.errno == 1045:
            return "MySQL rechazo el usuario o la contrasena de config.py."
        if e.errno == 1049:
            return "La base de datos configurada no existe: ejecuta schema.sql en MySQL."
        if e.errno in (2002, 2003, 2005):
            return "No se pudo conectar con el servidor MySQL (revisa host, puerto y estado del servicio)."
        if e.errno in (2006, 2013, 2055):
            return "Se perdio o agoto el tiempo de espera de la conexion con MySQL."
        if e.errno == 2026:
            return "Error SSL al conectar con MySQL (revisa ssl_ca en config.py)."
        # errno 1644 = SIGNAL lanzado por trigger
        if e.errno == 1644:
            return e.msg if e.msg else "Operacion rechazada por la base de datos."
        return f"Error de base de datos: {e.msg}"

    def consultar(self, sql, params=()):
        """Ejecuta un SELECT y regresa una lista de diccionarios reutilizando la conexion."""
        cursor = None
        try:
            conexion = self.conectar()
            cursor = conexion.cursor(dictionary=True)
            self._set_usuario_app(cursor)
            cursor.execute(sql, params)
            filas = cursor.fetchall()
            self.ultimo_error = ""
            return filas
        except (Error, OSError, TimeoutError, ValueError) as e:
            self.ultimo_error = self._traducir_error(e)
            print(f"Error en consulta: {e}")
            if isinstance(e, Error) and e.errno in (2002, 2003, 2005, 2006, 2013, 2026, 2055):
                self._conn = None
            elif not isinstance(e, Error):
                self._conn = None
            return []
        finally:
            if cursor is not None:
                try:
                    cursor.close()
                except Exception:
                    pass

    def escribir(self, sql, params=()):
        """INSERT/UPDATE/DELETE con commit y rollback. True si se guardo."""
        cursor = None
        conexion = None
        try:
            conexion = self.conectar()
            cursor = conexion.cursor()
            self._set_usuario_app(cursor)
            cursor.execute(sql, params)
            conexion.commit()            # sin commit el cambio no queda guardado
            self.ultimo_id = cursor.lastrowid
            self.ultimo_error = ""
            return True
        except (Error, OSError, TimeoutError, ValueError) as e:
            self.ultimo_error = self._traducir_error(e)
            print(f"Error al escribir: {e}")
            if conexion is not None:
                try:
                    conexion.rollback()      # deshace lo pendiente de la transaccion
                except Exception:
                    pass
            if isinstance(e, Error) and e.errno in (2002, 2003, 2005, 2006, 2013, 2026, 2055):
                self._conn = None
            elif not isinstance(e, Error):
                self._conn = None
            return False
        finally:
            if cursor is not None:
                try:
                    cursor.close()
                except Exception:
                    pass

    def transaccion(self, pasos, mensaje_fallo="La operacion no se pudo aplicar."):
        """Ejecuta varias sentencias como una sola unidad: todas o ninguna.
        pasos: lista de (sql, params, exigir_filas). Si exigir_filas es True y el
        paso no modifico ninguna fila, se cancela todo con rollback."""
        cursor = None
        conexion = None
        try:
            conexion = self.conectar()
            cursor = conexion.cursor()
            self._set_usuario_app(cursor)
            for sql, params, exigir_filas in pasos:
                cursor.execute(sql, params)
                if exigir_filas and cursor.rowcount == 0:
                    conexion.rollback()
                    self.ultimo_error = mensaje_fallo
                    return False
            conexion.commit()
            self.ultimo_error = ""
            return True
        except (Error, OSError, TimeoutError, ValueError) as e:
            self.ultimo_error = self._traducir_error(e)
            print(f"Error en transaccion: {e}")
            if conexion is not None:
                try:
                    conexion.rollback()
                except Exception:
                    pass
            if isinstance(e, Error) and e.errno in (2002, 2003, 2005, 2006, 2013, 2026, 2055):
                self._conn = None
            elif not isinstance(e, Error):
                self._conn = None
            return False
        finally:
            if cursor is not None:
                try:
                    cursor.close()
                except Exception:
                    pass

    # Elimina un registro de la base de datos comprobando que la tabla esté permitida
    def eliminar_registro(self, tabla, id_registro):
        if tabla not in TABLAS_ELIMINABLES:
            self.ultimo_error = "Tabla no permitida."
            return False
        return self.escribir(f"DELETE FROM {tabla} WHERE {TABLAS_ELIMINABLES[tabla]} = %s", (id_registro,))

    # Usuarios y sesion

    def autenticar(self, usuario, password):
        """Regresa los datos del usuario si el login es correcto; si no, None."""
        filas = self.consultar(
            "SELECT id_usuario, nombre, rol, password_hash, debe_cambiar_password "
            "FROM usuarios WHERE usuario = %s AND activo = 1",
            (usuario,),
        )
        if filas and verificar_password(password, filas[0]["password_hash"]):
            # Guardar el id para que los triggers de auditoria sepan quien actua
            self._id_usuario_app = filas[0]["id_usuario"]
            return filas[0]
        return None

    # Consulta todos los usuarios para la tabla de administración
    def listar_usuarios(self):
        return self.consultar(
            "SELECT id_usuario, nombre, usuario, rol, activo FROM usuarios ORDER BY nombre"
        )

    # Obtiene solo los usuarios con cuenta activa
    def obtener_usuarios(self):
        return self.consultar("SELECT id_usuario, nombre, rol FROM usuarios WHERE activo = 1 ORDER BY nombre")

    # Obtiene los docentes y personal a cargo para los selectores
    def obtener_docentes(self):
        # El responsable del laboratorio tambien puede impartir practicas
        return self.consultar(
            "SELECT id_usuario, nombre FROM usuarios "
            "WHERE rol IN ('Docente', 'Responsable') AND activo = 1 ORDER BY nombre"
        )

    # Registra una nueva cuenta de usuario en el sistema
    def insertar_usuario(self, nombre, usuario, rol, password_hash):
        return self.escribir(
            "INSERT INTO usuarios (nombre, usuario, password_hash, rol, debe_cambiar_password) "
            "VALUES (%s, %s, %s, %s, 1)",
            (nombre, usuario, password_hash, rol),
        )

    # Actualiza la información y estado activo de un usuario
    def actualizar_usuario(self, id_usuario, nombre, usuario, rol, activo):
        return self.escribir(
            "UPDATE usuarios SET nombre = %s, usuario = %s, rol = %s, activo = %s WHERE id_usuario = %s",
            (nombre, usuario, rol, activo, id_usuario),
        )

    # Actualiza la contraseña encriptada del usuario
    def cambiar_password(self, id_usuario, password_hash, forzar_cambio=False):
        return self.escribir(
            "UPDATE usuarios SET password_hash = %s, debe_cambiar_password = %s WHERE id_usuario = %s",
            (password_hash, 1 if forzar_cambio else 0, id_usuario),
        )

    def obtener_hash(self, id_usuario):
        filas = self.consultar("SELECT password_hash FROM usuarios WHERE id_usuario = %s", (id_usuario,))
        return filas[0]["password_hash"] if filas else None

    # Horario y programa de practicas

    # Consulta las clases de la semana para armar la cuadrícula del horario
    def listar_horario(self):
        # sig_lcq: horario_clases solo guarda id_grupo; los datos del grupo vienen de la vista v_horario_semanal
        return self.consultar(
            "SELECT v.id_horario, v.dia, v.hora_inicio, v.hora_fin, "
            "v.grupo AS clave, v.materia, v.carrera, v.docente, "
            "g.id_docente, g.id_asignatura, "
            "s.id_familia AS familia "
            "FROM v_horario_semanal v "
            "JOIN horario_clases h ON h.id_horario = v.id_horario "
            "JOIN grupos g ON g.id_grupo = h.id_grupo "
            "JOIN asignaturas s ON s.id_asignatura = g.id_asignatura "
            "ORDER BY FIELD(v.dia, 'Lunes', 'Martes', 'Miercoles', 'Jueves', 'Viernes'), v.hora_inicio"
        )

    # Agrega una nueva clase al horario semanal
    def insertar_horario(self, dia, hora_inicio, hora_fin, materia, clave, carrera, familia, id_docente):
        # En sig_lcq el horario se enlaza mediante grupos; para compatibilidad con la UI
        # intentamos encontrar el grupo existente o usamos el primero que coincida.
        # El campo "clave" en la UI es "clave-letra" (ej. "INC 1025-A"); extraemos solo la clave de asignatura.
        return self.escribir(
            "INSERT INTO horario_clases (id_grupo, dia, hora_inicio, hora_fin) "
            "SELECT g.id_grupo, %s, %s, %s "
            "FROM grupos g "
            "JOIN asignaturas a ON a.id_asignatura = g.id_asignatura "
            "JOIN familias_practica f ON f.id_familia = a.id_familia "
            "WHERE g.id_docente = %s AND a.id_familia = %s "
            "LIMIT 1",
            (dia, hora_inicio, hora_fin, id_docente, familia),
        )

    # Actualiza el día u horario de una clase
    def actualizar_horario(self, id_horario, dia, hora_inicio, hora_fin, materia, clave, carrera, familia, id_docente):
        return self.escribir(
            "UPDATE horario_clases SET dia = %s, hora_inicio = %s, hora_fin = %s WHERE id_horario = %s",
            (dia, hora_inicio, hora_fin, id_horario),
        )

    # Consulta el programa semestral de temas por semana
    def listar_programa(self):
        # Mapea semanas -> temas por familia, equivalente al antiguo programa_semanal
        return self.consultar(
            "SELECT s.numero AS semana, s.fecha_inicio, s.fecha_fin, "
            "COALESCE(pt.id_familia, 'TODAS') AS familia, "
            "pt.tema, s.tipo "
            "FROM semanas s "
            "JOIN programa_temas pt ON pt.id_semana = s.id_semana "
            "ORDER BY s.numero, FIELD(pt.id_familia, NULL, 'IQ_IA', 'IE_IEM_ISC', 'II', 'IGE')"
        )

    def tema_programado(self, fecha, familia):
        """Tema que toca en esa fecha para la familia de materia."""
        filas = self.consultar(
            "SELECT pt.tema, s.tipo FROM semanas s "
            "JOIN programa_temas pt ON pt.id_semana = s.id_semana "
            "WHERE %s BETWEEN s.fecha_inicio AND s.fecha_fin "
            "AND (pt.id_familia = %s OR pt.id_familia IS NULL) "
            "ORDER BY (pt.id_familia IS NULL) DESC LIMIT 1",
            (fecha, familia),
        )
        return filas[0] if filas else None

    # Practicas

    # Obtiene las prácticas registradas con filtros por fecha, docente o palabra clave
    def listar_practicas(self, texto=None, desde=None, hasta=None, id_docente=None):
        # sig_lcq: practicas tiene id_grupo en lugar de id_docente/materia/grupo directos.
        # La materia, grupo, docente se obtienen via JOIN.
        sql = (
            "SELECT p.id_practica, p.tipo, "
            "CONCAT(a.clave, '-', COALESCE(g.letra, '?')) AS grupo, "
            "a.nombre AS materia, "
            "u.nombre AS docente, "
            "p.fecha_programada, "
            f"{_hora('p.hora_inicio')} AS hora_inicio, {_hora('p.hora_fin')} AS hora_fin, "
            "p.tema, p.estado, "
            "g.id_docente, "
            "(SELECT h.id_horario FROM horario_clases h WHERE h.id_grupo = p.id_grupo LIMIT 1) AS id_horario "
            "FROM practicas p "
            "JOIN grupos g ON g.id_grupo = p.id_grupo "
            "JOIN asignaturas a ON a.id_asignatura = g.id_asignatura "
            "JOIN usuarios u ON u.id_usuario = g.id_docente "
            "WHERE 1 = 1 "
        )
        params = []
        if texto:
            sql += "AND (a.nombre LIKE %s OR CONCAT(a.clave, '-', COALESCE(g.letra, '?')) LIKE %s OR u.nombre LIKE %s OR p.tema LIKE %s) "
            params += [f"%{texto}%"] * 4
        if desde:
            sql += "AND p.fecha_programada >= %s "
            params.append(desde)
        if hasta:
            sql += "AND p.fecha_programada <= %s "
            params.append(hasta)
        if id_docente:
            sql += "AND g.id_docente = %s "
            params.append(id_docente)
        sql += "ORDER BY p.fecha_programada DESC, p.hora_inicio"
        return self.consultar(sql, tuple(params))

    def empalmes(self, fecha, hora_inicio, hora_fin, excluir_id=0):
        """Practicas que ocupan el laboratorio en ese horario."""
        return self.consultar(
            "SELECT p.id_practica, CONCAT(a.clave, '-', COALESCE(g.letra, '?')) AS grupo, "
            f"{_hora('p.hora_inicio')} AS hora_inicio, {_hora('p.hora_fin')} AS hora_fin "
            "FROM practicas p "
            "JOIN grupos g ON g.id_grupo = p.id_grupo "
            "JOIN asignaturas a ON a.id_asignatura = g.id_asignatura "
            "WHERE p.fecha_programada = %s AND p.estado <> 'Suspendida' "
            "AND p.hora_inicio < %s AND p.hora_fin > %s AND p.id_practica <> %s",
            (fecha, hora_fin, hora_inicio, excluir_id),
        )

    # Agenda una nueva práctica en el sistema asociada a su grupo
    def insertar_practica(self, tipo, materia, id_docente, grupo, fecha, hora_inicio, hora_fin, tema, id_horario):
        # En sig_lcq se inserta usando id_grupo (obtenido desde el horario seleccionado)
        if id_horario:
            sql_grupo = "SELECT id_grupo FROM horario_clases WHERE id_horario = %s LIMIT 1"
            filas = self.consultar(sql_grupo, (id_horario,))
            id_grupo = filas[0]["id_grupo"] if filas else None
        else:
            # Sin horario: buscar el grupo del docente
            filas = self.consultar(
                "SELECT g.id_grupo FROM grupos g WHERE g.id_docente = %s LIMIT 1", (id_docente,)
            )
            id_grupo = filas[0]["id_grupo"] if filas else None
        if id_grupo is None:
            self.ultimo_error = "No se encontro el grupo asociado al docente o al horario."
            return False
        return self.escribir(
            "INSERT INTO practicas (id_grupo, tipo, fecha_programada, hora_inicio, hora_fin, tema) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (id_grupo, tipo, fecha, hora_inicio, hora_fin, tema),
        )

    # Modifica la fecha, horario o tema de una práctica agendada
    def actualizar_practica(self, id_practica, tipo, materia, id_docente, grupo, fecha, hora_inicio, hora_fin,
                            tema, id_horario):
        return self.escribir(
            "UPDATE practicas SET tipo = %s, fecha_programada = %s, "
            "hora_inicio = %s, hora_fin = %s, tema = %s WHERE id_practica = %s",
            (tipo, fecha, hora_inicio, hora_fin, tema, id_practica),
        )

    # Actualiza el estado de la práctica (Programada, Realizada o Suspendida)
    def cambiar_estado_practica(self, id_practica, estado):
        return self.escribir("UPDATE practicas SET estado = %s WHERE id_practica = %s", (estado, id_practica))

    # --- insumos de cada practica (tabla pivote)
    # Consulta los reactivos y materiales requeridos para una práctica
    def listar_insumos(self, id_practica):
        # sig_lcq: practica_insumos usa id_articulo (no id_inventario)
        return self.consultar(
            "SELECT a.id_articulo AS id_inventario, a.nombre, c.nombre AS categoria, "
            "pi.cantidad_requerida, a.cantidad AS existencia, "
            "a.estado, r.fecha_caducidad "
            "FROM practica_insumos pi "
            "JOIN articulos a ON a.id_articulo = pi.id_articulo "
            "JOIN categorias c ON c.id_categoria = a.id_categoria "
            "LEFT JOIN reactivos r ON r.id_articulo = a.id_articulo "
            "WHERE pi.id_practica = %s ORDER BY c.nombre, a.nombre",
            (id_practica,),
        )

    # Asigna o actualiza la cantidad de un material necesario para la práctica
    def agregar_insumo(self, id_practica, id_inventario, cantidad):
        # id_inventario en la UI = id_articulo en la BD
        return self.escribir(
            "INSERT INTO practica_insumos (id_practica, id_articulo, cantidad_requerida) VALUES (%s, %s, %s) "
            "ON DUPLICATE KEY UPDATE cantidad_requerida = %s",
            (id_practica, id_inventario, cantidad, cantidad),
        )

    # Retira un insumo de la lista de la práctica
    def quitar_insumo(self, id_practica, id_inventario):
        return self.escribir(
            "DELETE FROM practica_insumos WHERE id_practica = %s AND id_articulo = %s",
            (id_practica, id_inventario),
        )

    # Inventario y bitacora

    # Consulta los artículos disponibles en inventario con filtros por categoría y búsqueda
    def listar_inventario(self, categoria=None, texto=None, solo_alertas=False):
        sql = _SQL_INV_BASE + "WHERE 1 = 1 "
        params = []
        if categoria:
            sql += "AND c.nombre = %s "
            params.append(categoria)
        if texto:
            sql += "AND (a.nombre LIKE %s OR a.observaciones LIKE %s) "
            params += [f"%{texto}%"] * 2
        if solo_alertas:
            sql += (
                "AND (a.estado IN ('Caducado', 'Agotado', 'Dañado') OR "
                "(r.fecha_caducidad IS NOT NULL AND r.fecha_caducidad <= DATE_ADD(CURDATE(), INTERVAL 30 DAY))) "
            )
        sql += "ORDER BY c.nombre, a.nombre"
        return self.consultar(sql, tuple(params))

    def insertar_articulo(self, nombre, categoria, cantidad, estado, fecha_caducidad, observaciones, id_usuario):
        """Alta de articulo en sig_lcq.
        1) Busca el id_categoria por nombre.
        2) Inserta en articulos.
        3) Si es Reactivo, inserta en reactivos con la fecha de caducidad.
        4) Si tiene existencia inicial, registra el movimiento (el trigger ajusta la cantidad)."""
        # Obtener id_categoria
        cats = self.consultar("SELECT id_categoria FROM categorias WHERE nombre = %s", (categoria,))
        if not cats:
            self.ultimo_error = f"Categoría '{categoria}' no existe en la base de datos."
            return False
        id_categoria = cats[0]["id_categoria"]

        pasos = [
            (
                "INSERT INTO articulos (nombre, id_categoria, cantidad, estado, observaciones) "
                "VALUES (%s, %s, 0, %s, %s)",
                (nombre, id_categoria, estado, observaciones),
                True,
            ),
        ]
        # Si es reactivo, insertar en tabla reactivos
        if categoria == "Reactivo":
            pasos.append((
                "INSERT INTO reactivos (id_articulo, fecha_caducidad) VALUES (LAST_INSERT_ID(), %s)",
                (fecha_caducidad,),
                True,
            ))
        # Registrar movimiento inicial si hay cantidad (el trigger T2 actualiza articulos.cantidad)
        if cantidad and int(cantidad) > 0:
            pasos.append((
                "INSERT INTO movimientos_inventario (id_articulo, id_usuario, tipo, cantidad, observacion) "
                "VALUES (LAST_INSERT_ID(), %s, 'Entrada', %s, 'Alta de artículo')",
                (id_usuario, cantidad),
                True,
            ))
        return self.transaccion(pasos)

    def aplicar_importacion(self, registros, id_usuario, actualizar_existentes=True):
        """Guarda las filas de una importacion de Excel en UNA sola transaccion."""
        pasos = []
        for r in registros:
            actual = r["existente"]
            if r["accion"] == "nuevo":
                # Obtener id_categoria (asumimos que la categoría ya existe en la BD)
                # Lo hacemos con una subconsulta inline para mantener la transaccion
                pasos.append((
                    "INSERT INTO articulos (nombre, id_categoria, cantidad, estado, observaciones) "
                    "SELECT %s, id_categoria, 0, %s, %s FROM categorias WHERE nombre = %s",
                    (r["nombre"], r["estado"] or "Bueno", r["observaciones"], r["categoria"]),
                    True,
                ))
                if r["categoria"] == "Reactivo":
                    pasos.append((
                        "INSERT INTO reactivos (id_articulo, fecha_caducidad) VALUES (LAST_INSERT_ID(), %s)",
                        (r["fecha_caducidad"],),
                        True,
                    ))
                if r["cantidad"] > 0:
                    pasos.append((
                        "INSERT INTO movimientos_inventario (id_articulo, id_usuario, tipo, cantidad, observacion) "
                        "VALUES (LAST_INSERT_ID(), %s, 'Entrada', %s, 'Importación desde Excel')",
                        (id_usuario, r["cantidad"]),
                        True,
                    ))
            elif r["accion"] == "actualizar" and actualizar_existentes:
                id_art = actual["id_inventario"]   # alias que listar_inventario devuelve
                campos, valores = [], []
                for campo in ("estado", "observaciones"):
                    if r[campo] is not None:
                        campos.append(f"{campo} = %s")
                        valores.append(r[campo])
                diferencia = r["cantidad"] - actual["cantidad"]
                if campos:
                    pasos.append((f"UPDATE articulos SET {', '.join(campos)} WHERE id_articulo = %s",
                                  tuple(valores) + (id_art,), False))
                # Actualizar fecha_caducidad en reactivos si aplica
                if r["categoria"] == "Reactivo" and r["fecha_caducidad"] is not None:
                    pasos.append((
                        "UPDATE reactivos SET fecha_caducidad = %s WHERE id_articulo = %s",
                        (r["fecha_caducidad"], id_art), False,
                    ))
                if diferencia != 0:
                    pasos.append((
                        "INSERT INTO movimientos_inventario (id_articulo, id_usuario, tipo, cantidad, observacion) "
                        "VALUES (%s, %s, %s, %s, 'Ajuste por importación desde Excel')",
                        (id_art, id_usuario, "Entrada" if diferencia > 0 else "Salida", abs(diferencia)),
                        True,
                    ))
        if not pasos:
            return True
        return self.transaccion(pasos)

    # Modifica la información, categoría o estado de un artículo
    def actualizar_articulo(self, id_inventario, nombre, categoria, estado, fecha_caducidad, observaciones):
        # id_inventario en UI = id_articulo en BD
        # Obtener id_categoria
        cats = self.consultar("SELECT id_categoria FROM categorias WHERE nombre = %s", (categoria,))
        if not cats:
            self.ultimo_error = f"Categoría '{categoria}' no existe en la base de datos."
            return False
        id_categoria = cats[0]["id_categoria"]
        pasos = [
            (
                "UPDATE articulos SET nombre = %s, id_categoria = %s, estado = %s, observaciones = %s "
                "WHERE id_articulo = %s",
                (nombre, id_categoria, estado, observaciones, id_inventario),
                True,
            ),
        ]
        # Actualizar o crear registro en reactivos si la categoria es Reactivo
        if categoria == "Reactivo":
            pasos.append((
                "INSERT INTO reactivos (id_articulo, fecha_caducidad) VALUES (%s, %s) "
                "ON DUPLICATE KEY UPDATE fecha_caducidad = %s",
                (id_inventario, fecha_caducidad, fecha_caducidad),
                False,
            ))
        return self.transaccion(pasos)

    def registrar_movimiento(self, id_inventario, id_usuario, tipo, cantidad, observacion=None, id_practica=None):
        """Entrada o Salida. El trigger T1/T2 de sig_lcq valida las existencias y
        actualiza articulos.cantidad automaticamente."""
        # id_inventario en UI = id_articulo en BD
        return self.escribir(
            "INSERT INTO movimientos_inventario "
            "(id_articulo, id_usuario, id_practica, tipo, cantidad, observacion) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (id_inventario, id_usuario, id_practica, tipo, cantidad, observacion),
        )

    def actualizar_estados_automaticos(self, forzar=False):
        """Marca como Caducado lo vencido. Se ejecuta como maximo una vez cada 10 minutos para agilizar la UI."""
        ahora = time.time()
        if not forzar and (ahora - self._ultimo_check_estados) < 600:
            return True
        self._ultimo_check_estados = ahora
        return self.escribir(
            "UPDATE articulos a "
            "JOIN reactivos r ON r.id_articulo = a.id_articulo "
            "SET a.estado = 'Caducado' "
            "WHERE r.fecha_caducidad IS NOT NULL AND r.fecha_caducidad < CURDATE() AND a.estado <> 'Caducado'",
        )

    # Obtiene el historial de movimientos de inventario con filtros de fecha y tipo
    def listar_bitacora(self, texto=None, tipo=None, desde=None, hasta=None, limite=500):
        sql = (
            "SELECT m.id_movimiento, m.fecha, m.tipo, a.nombre AS articulo, "
            "c.nombre AS categoria, m.cantidad, "
            "u.nombre AS responsable, m.observacion "
            "FROM movimientos_inventario m "
            "JOIN articulos a ON a.id_articulo = m.id_articulo "
            "JOIN categorias c ON c.id_categoria = a.id_categoria "
            "JOIN usuarios u ON u.id_usuario = m.id_usuario WHERE 1 = 1 "
        )
        params = []
        if texto:
            sql += "AND (a.nombre LIKE %s OR u.nombre LIKE %s OR m.observacion LIKE %s) "
            params += [f"%{texto}%"] * 3
        if tipo:
            sql += "AND m.tipo = %s "
            params.append(tipo)
        if desde:
            sql += "AND DATE(m.fecha) >= %s "
            params.append(desde)
        if hasta:
            sql += "AND DATE(m.fecha) <= %s "
            params.append(hasta)
        sql += "ORDER BY m.fecha DESC, m.id_movimiento DESC LIMIT %s"
        params.append(limite)
        return self.consultar(sql, tuple(params))

    # Incidencias

    # Consulta la lista de incidencias y problemas reportados en el laboratorio
    def listar_incidencias(self, estado=None, solo_adeudos=False, texto=None):
        # sig_lcq: incidencias usa id_articulo (no id_inventario), y no tiene alumno_responsable
        # sino id_usuario_responsable. Para mantener la UI se usa descripcion como "alumno_responsable".
        sql = (
            "SELECT i.id_incidencia, i.tipo, i.descripcion, "
            "NULL AS alumno_responsable, "          # campo no existe en sig_lcq; placeholder
            "i.cantidad_afectada, "
            "i.estado, i.fecha_reporte, "
            "CONCAT(a2.clave, '-', COALESCE(g.letra, '?')) AS grupo_practica, "
            "art.nombre AS articulo, "
            "u.nombre AS reporta, "
            "i.id_practica, "
            "i.id_articulo AS id_inventario "
            "FROM incidencias i "
            "LEFT JOIN practicas p ON p.id_practica = i.id_practica "
            "LEFT JOIN grupos g ON g.id_grupo = p.id_grupo "
            "LEFT JOIN asignaturas a2 ON a2.id_asignatura = g.id_asignatura "
            "LEFT JOIN articulos art ON art.id_articulo = i.id_articulo "
            "LEFT JOIN usuarios u ON u.id_usuario = i.id_usuario_reporta "
            "WHERE 1 = 1 "
        )
        params = []
        if estado:
            sql += "AND i.estado = %s "
            params.append(estado)
        if solo_adeudos:
            sql += "AND i.id_usuario_responsable IS NOT NULL "
        if texto:
            sql += "AND (i.descripcion LIKE %s OR art.nombre LIKE %s) "
            params += [f"%{texto}%"] * 2
        sql += "ORDER BY (i.estado = 'Abierta') DESC, i.fecha_reporte DESC"
        return self.consultar(sql, tuple(params))

    # Guarda un nuevo reporte de incidencia o material dañado
    def insertar_incidencia(self, id_practica, id_inventario, id_usuario, tipo, descripcion, alumno, cantidad):
        # alumno no existe en sig_lcq; se guarda en descripcion si viene
        desc_completa = descripcion
        if alumno:
            desc_completa = f"[Responsable: {alumno}] {descripcion}"
        return self.escribir(
            "INSERT INTO incidencias (id_practica, id_articulo, id_usuario_reporta, tipo, descripcion, "
            "cantidad_afectada) VALUES (%s, %s, %s, %s, %s, %s)",
            (id_practica, id_inventario, id_usuario, tipo, desc_completa, cantidad),
        )

    # Modifica los datos de una incidencia reportada
    def actualizar_incidencia(self, id_incidencia, id_practica, id_inventario, tipo, descripcion, alumno, cantidad):
        desc_completa = descripcion
        if alumno:
            desc_completa = f"[Responsable: {alumno}] {descripcion}"
        return self.escribir(
            "UPDATE incidencias SET id_practica = %s, id_articulo = %s, tipo = %s, descripcion = %s, "
            "cantidad_afectada = %s WHERE id_incidencia = %s",
            (id_practica, id_inventario, tipo, desc_completa, cantidad, id_incidencia),
        )

    # Cambia el estado de la incidencia a Resuelta o la reabre
    def cambiar_estado_incidencia(self, id_incidencia, resuelta):
        if resuelta:
            return self.escribir(
                "UPDATE incidencias SET estado = 'Resuelta', fecha_resolucion = NOW() WHERE id_incidencia = %s",
                (id_incidencia,),
            )
        return self.escribir(
            "UPDATE incidencias SET estado = 'Abierta', fecha_resolucion = NULL WHERE id_incidencia = %s",
            (id_incidencia,),
        )

    # Residentes

    # Consulta los residentes registrados y suma sus horas acumuladas en tiempo real
    def listar_residentes(self, id_usuario=None):
        # sig_lcq: las horas acumuladas se calculan via vista v_avance_residentes, no se guardan
        sql = (
            "SELECT r.id_residente, r.nombre, r.meta_horas, r.actividad, r.id_usuario, "
            "COALESCE(SUM(h.horas), 0) AS horas_acumuladas "
            "FROM residentes_control r "
            "LEFT JOIN registro_horas h ON h.id_residente = r.id_residente "
        )
        params = ()
        if id_usuario:
            sql += "WHERE r.id_usuario = %s "
            params = (id_usuario,)
        sql += "GROUP BY r.id_residente, r.nombre, r.meta_horas, r.actividad, r.id_usuario ORDER BY r.nombre"
        filas = self.consultar(sql, params)
        for f in filas:
            f["horas_acumuladas"] = int(f.get("horas_acumuladas") or 0)
            f["meta_horas"] = int(f.get("meta_horas") or 500)
        return filas

    # Registra un nuevo residente de servicio en el sistema
    def insertar_residente(self, id_usuario, nombre, actividad, meta_horas):
        return self.escribir(
            "INSERT INTO residentes_control (id_usuario, nombre, actividad, meta_horas) VALUES (%s, %s, %s, %s)",
            (id_usuario, nombre, actividad, meta_horas),
        )

    # Actualiza los datos o meta de horas de un residente
    def actualizar_residente(self, id_residente, id_usuario, nombre, actividad, meta_horas):
        return self.escribir(
            "UPDATE residentes_control SET id_usuario = %s, nombre = %s, actividad = %s, meta_horas = %s "
            "WHERE id_residente = %s",
            (id_usuario, nombre, actividad, meta_horas, id_residente),
        )

    def registrar_horas(self, id_residente, fecha, horas, actividad):
        """Guarda la captura en registro_horas. Las horas acumuladas se calculan con SUM en listar_residentes."""
        return self.escribir(
            "INSERT INTO registro_horas (id_residente, fecha, horas, actividad) VALUES (%s, %s, %s, %s)",
            (id_residente, fecha, horas, actividad),
        )

    def listar_registro_horas(self, id_residente):
        return self.consultar(
            "SELECT id_registro, fecha, horas, actividad FROM registro_horas "
            "WHERE id_residente = %s ORDER BY fecha DESC, id_registro DESC",
            (id_residente,),
        )


    # Dashboard

    # Calcula los totales numéricos para las tarjetas del panel principal en una sola consulta rápida
    def contadores_dashboard(self):
        sql = (
            "SELECT "
            "(SELECT COUNT(*) FROM practicas WHERE estado = 'Programada' AND fecha_programada >= CURDATE()) AS practicas_proximas, "
            "(SELECT COUNT(*) FROM practicas WHERE estado = 'Programada' AND fecha_programada = CURDATE()) AS practicas_hoy, "
            "(SELECT COUNT(*) FROM incidencias WHERE estado = 'Abierta') AS incidencias_abiertas, "
            "(SELECT COUNT(*) FROM articulos a "
            " JOIN reactivos r ON r.id_articulo = a.id_articulo "
            " WHERE (a.estado = 'Caducado' "
            "   OR (r.fecha_caducidad IS NOT NULL AND r.fecha_caducidad <= DATE_ADD(CURDATE(), INTERVAL 30 DAY)))) AS por_caducar, "
            "(SELECT COUNT(*) FROM articulos WHERE estado IN ('Agotado', 'Dañado')) AS agotados_danados, "
            "(SELECT COALESCE(SUM(horas), 0) FROM registro_horas) AS horas_residentes"
        )
        filas = self.consultar(sql)
        if filas:
            fila = filas[0]
            return {
                "practicas_proximas": int(fila.get("practicas_proximas") or 0),
                "practicas_hoy": int(fila.get("practicas_hoy") or 0),
                "incidencias_abiertas": int(fila.get("incidencias_abiertas") or 0),
                "por_caducar": int(fila.get("por_caducar") or 0),
                "agotados_danados": int(fila.get("agotados_danados") or 0),
                "horas_residentes": int(fila.get("horas_residentes") or 0),
            }
        return {
            "practicas_proximas": 0, "practicas_hoy": 0, "incidencias_abiertas": 0,
            "por_caducar": 0, "agotados_danados": 0, "horas_residentes": 0
        }

    # Agrupa y suma las existencias por categoría para la gráfica de barras
    def existencias_por_categoria(self):
        return self.consultar(
            "SELECT c.nombre AS categoria, SUM(a.cantidad) AS total "
            "FROM articulos a JOIN categorias c ON c.id_categoria = a.id_categoria "
            "GROUP BY c.nombre ORDER BY total DESC"
        )

    # Obtiene las siguientes prácticas agendadas para el panel principal
    def proximas_practicas(self, limite=6):
        return self.consultar(
            "SELECT p.fecha_programada, "
            f"{_hora('p.hora_inicio')} AS hora_inicio, {_hora('p.hora_fin')} AS hora_fin, "
            "CONCAT(a.clave, '-', COALESCE(g.letra, '?')) AS grupo, "
            "p.tema, u.nombre AS docente "
            "FROM practicas p "
            "JOIN grupos g ON g.id_grupo = p.id_grupo "
            "JOIN asignaturas a ON a.id_asignatura = g.id_asignatura "
            "JOIN usuarios u ON u.id_usuario = g.id_docente "
            "WHERE p.estado = 'Programada' AND p.fecha_programada >= CURDATE() "
            "ORDER BY p.fecha_programada, p.hora_inicio LIMIT %s",
            (limite,),
        )

    # Consulta los artículos que requieren atención (caducados, dañados o agotados)
    def alertas_inventario(self, limite=8):
        return self.consultar(
            "SELECT a.nombre, c.nombre AS categoria, a.cantidad, a.estado, r.fecha_caducidad "
            "FROM articulos a "
            "JOIN categorias c ON c.id_categoria = a.id_categoria "
            "LEFT JOIN reactivos r ON r.id_articulo = a.id_articulo "
            "WHERE a.estado IN ('Caducado', 'Agotado', 'Dañado') OR "
            "(r.fecha_caducidad IS NOT NULL AND r.fecha_caducidad <= DATE_ADD(CURDATE(), INTERVAL 30 DAY)) "
            "ORDER BY FIELD(a.estado, 'Caducado', 'Dañado', 'Agotado'), a.nombre LIMIT %s",
            (limite,),
        )
