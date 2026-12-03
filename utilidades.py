# utilidades.py
# Reune: etiquetas, tema, seguridad, importador, reportes y respaldo.

import dataclasses
import hashlib
import hmac
import os
import subprocess
import unicodedata
from datetime import date, datetime
from pathlib import Path
from xml.sax.saxutils import escape

import flet as ft


# Seccion: etiquetas

"""Codigos internos de la base de datos -> texto que se muestra en pantalla y en los reportes.

En MySQL los valores se guardan sin tildes (Danado, Plastico, Miercoles...) para que las
comparaciones sean simples y estables. Esta tabla los traduce al espanol correcto solo al
mostrarlos: el programa compara y guarda siempre el codigo, y al usuario le muestra la etiqueta."""

ETIQUETAS = {
    "Danado": "Dañado",          # por si algún registro viejo trae el codigo sin tilde
    "Dañado": "Dañado",          # sig_lcq usa el ENUM con tilde; se regresa igual
    "Plastico": "Plástico",
    "Electrico": "Eléctrico",
    "Recuperacion": "Recuperación",
    "Miercoles": "Miércoles",
    "Sabado": "Sábado",
    "Practica": "Práctica",
    "Suspension": "Suspensión",
}


# Traduce códigos internos a texto en español con acentos para mostrar en pantalla
def mostrar(valor):
    """Etiqueta con tildes para un codigo interno; cualquier otro valor se regresa igual."""
    return ETIQUETAS.get(valor, valor)


# Seccion: tema


# Paleta de colores de la interfaz (modo claro por defecto)
AZUL = "#14185E"
AZUL_MEDIO = "#3A5BA9"
AZUL_CLARO = "#98B8E8"
AZUL_FONDO = "#EEF3FB"
VERDE = "#6BA514"
BLANCO = "#FFFFFF"
TEXTO = "#1B1F3B"
ROJO = "#C62828"
GRIS = "#6B7280"
FONDO_ROJO = "#FDECEA"
FONDO_AMBAR = "#FFF4CC"
FONDO_VERDE = "#E8F5E1"
FONDO_GRIS = "#EEEEEE"

# Colores de apoyo para encabezado, botones, tablas y horario
HEADER_BG = "#14185E"
BOTON_BG = "#14185E"
CELDA_VACIA = "#F7F9FC"
TABLA_ENCABEZADO_BG = "#D0E1F9"
BORDE_SUAVE = "#C5D8F2"
ES_OSCURO = False

COLOR_FAMILIA = {
    "IQ_IA": "#CFE0F7",
    "IE_IEM_ISC": "#DDEFC4",
    "II": "#E6E3F7",
    "IGE": "#FFEBC8",
}

# Carga la preferencia guardada de tema (oscuro o claro)
def cargar_preferencia_tema(page=None):
    global ES_OSCURO
    tema = None
    if page and hasattr(page, "client_storage"):
        try:
            tema = page.client_storage.get("modo_tema")
        except Exception:
            pass
    if not tema:
        ruta = Path(__file__).parent / ".tema"
        if ruta.exists():
            try:
                tema = ruta.read_text(encoding="utf-8").strip()
            except Exception:
                pass
    ES_OSCURO = (tema == "dark")
    return ES_OSCURO

# Guarda la preferencia de tema en la memoria local y archivo de la computadora
def guardar_preferencia_tema(page=None, oscuro=False):
    global ES_OSCURO
    ES_OSCURO = oscuro
    valor = "dark" if oscuro else "light"
    if page and hasattr(page, "client_storage"):
        try:
            page.client_storage.set("modo_tema", valor)
        except Exception:
            pass
    try:
        ruta = Path(__file__).parent / ".tema"
        ruta.write_text(valor, encoding="utf-8")
    except Exception:
        pass

# Aplica la paleta correspondiente (clara u oscura) a la interfaz
def aplicar_tema(page, oscuro=None):
    global AZUL, AZUL_MEDIO, AZUL_CLARO, AZUL_FONDO, VERDE, BLANCO, TEXTO, ROJO, GRIS
    global FONDO_ROJO, FONDO_AMBAR, FONDO_VERDE, FONDO_GRIS, HEADER_BG, BOTON_BG, CELDA_VACIA
    global TABLA_ENCABEZADO_BG, BORDE_SUAVE, COLOR_FAMILIA, ES_OSCURO

    if oscuro is None:
        oscuro = ES_OSCURO
    else:
        ES_OSCURO = oscuro

    if oscuro:
        # Paleta modo oscuro: fondos profundos, texto claro y botones de alto contraste
        AZUL = "#7EA6EC"
        AZUL_MEDIO = "#4D78D6"
        AZUL_CLARO = "#2B3854"
        AZUL_FONDO = "#1E2638"
        VERDE = "#6BA514"
        BLANCO = "#FFFFFF"         # Blanco puro para textos y leyendas de botones/tarjetas
        TEXTO = "#E8EDF5"
        ROJO = "#EF5350"
        GRIS = "#4B5563"
        FONDO_ROJO = "#3D1818"
        FONDO_AMBAR = "#35260C"
        FONDO_VERDE = "#153619"
        FONDO_GRIS = "#262E40"
        HEADER_BG = "#0D1220"
        BOTON_BG = "#3A5BA9"        # Azul visible y moderno para botones principales
        CELDA_VACIA = "#192234"
        TABLA_ENCABEZADO_BG = "#1F2A3F"
        BORDE_SUAVE = "#28344D"
        COLOR_FAMILIA = {
            "IQ_IA": "#243E63",
            "IE_IEM_ISC": "#284422",
            "II": "#362B57",
            "IGE": "#47351A",
        }
        page.theme_mode = ft.ThemeMode.DARK
        page.bgcolor = "#121826"
    else:
        # Paleta modo claro institucional
        AZUL = "#14185E"
        AZUL_MEDIO = "#3A5BA9"
        AZUL_CLARO = "#98B8E8"
        AZUL_FONDO = "#EEF3FB"
        VERDE = "#6BA514"
        BLANCO = "#FFFFFF"
        TEXTO = "#1B1F3B"
        ROJO = "#C62828"
        GRIS = "#6B7280"
        FONDO_ROJO = "#FDECEA"
        FONDO_AMBAR = "#FFF4CC"
        FONDO_VERDE = "#E8F5E1"
        FONDO_GRIS = "#EEEEEE"
        HEADER_BG = "#14185E"
        BOTON_BG = "#14185E"
        CELDA_VACIA = "#F7F9FC"
        TABLA_ENCABEZADO_BG = "#D0E1F9"
        BORDE_SUAVE = "#C5D8F2"
        COLOR_FAMILIA = {
            "IQ_IA": "#CFE0F7",
            "IE_IEM_ISC": "#DDEFC4",
            "II": "#E6E3F7",
            "IGE": "#FFEBC8",
        }
        page.theme_mode = ft.ThemeMode.LIGHT
        page.bgcolor = "#FFFFFF"

    page.theme = ft.Theme(color_scheme_seed="#3A5BA9")

DIAS_SEMANA = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
HORAS = [f"{h:02d}:00" for h in range(7, 20)]   # 07:00 a 19:00

# Familias de materia: cada una sigue su propia columna del programa de practicas
FAMILIAS = {
    "IQ_IA": "Q. Inorgánica (IQ, IA)",
    "IE_IEM_ISC": "Química (IE, IEM, ISC)",
    "II": "Química (II)",
    "IGE": "Fund. de Química (IGE)",
}


# Compatibilidad entre versiones de Flet

def _tiene_campo(clase, nombre):
    try:
        return nombre in [campo.name for campo in dataclasses.fields(clase)]
    except TypeError:
        return False


def al_elegir(dropdown, funcion):
    """El evento del Dropdown se llama on_select en Flet 1.x y on_change en versiones anteriores."""
    if _tiene_campo(ft.Dropdown, "on_select"):
        dropdown.on_select = funcion
    else:
        dropdown.on_change = funcion


# Genera un menú desplegable personalizado con soporte para búsqueda
def dropdown(etiqueta, ancho, opciones=(), icono=None, valor=None, buscable=False):
    """Dropdown con las opciones dadas. opciones: lista de textos o de (clave, texto).
    buscable=True permite escribir para filtrar la lista (util con muchos articulos)."""
    extra = {}
    if buscable and _tiene_campo(ft.Dropdown, "enable_filter"):
        extra = {"editable": True, "enable_filter": True}
    control = ft.Dropdown(label=etiqueta, width=ancho, leading_icon=icono, value=valor, **extra)
    control.options = crear_opciones(opciones)
    return control


def crear_opciones(opciones):
    resultado = []
    for opcion in opciones:
        if isinstance(opcion, tuple):
            resultado.append(ft.DropdownOption(key=str(opcion[0]), text=opcion[1]))
        else:
            # la clave es el codigo de la base; el texto visible lleva tildes y enies
            resultado.append(ft.DropdownOption(key=opcion, text=mostrar(opcion)))
    return resultado


_selectores = {}


def selector_de_archivos(page):
    """FilePicker de la pagina. En Flet 1.x es un servicio: se agrega una sola vez a page.services
    y se reutiliza (si cada pantalla creara uno nuevo se irian acumulando)."""
    if id(page) not in _selectores:
        selector = ft.FilePicker()
        page.services.append(selector)
        page.update()
        _selectores[id(page)] = selector
    return _selectores[id(page)]


def abrir_dialogo(page, dialogo):
    # Flet 1.x usa page.show_dialog; las versiones anteriores usaban page.open
    if hasattr(page, "show_dialog"):
        page.show_dialog(dialogo)
    else:
        page.open(dialogo)


# Controles pequenos reutilizables

def boton(texto, icono, on_click, color=None):
    # El color de fondo usa BOTON_BG si no se especifica; el texto es blanco para alto contraste
    fondo = color if color is not None else BOTON_BG
    return ft.Button(texto, icon=icono, on_click=on_click, style=ft.ButtonStyle(bgcolor=fondo, color="#FFFFFF"))


def boton_icono(icono, tooltip, on_click, color=AZUL):
    return ft.IconButton(icon=icono, tooltip=tooltip, icon_color=color, on_click=on_click)


def titulo_seccion(icono, texto):
    return ft.Row(
        controls=[
            ft.Icon(icono, size=30, color=AZUL),
            ft.Text(texto, size=24, weight=ft.FontWeight.BOLD, color=AZUL),
        ]
    )


def subtitulo(texto):
    return ft.Text(texto, size=16, weight=ft.FontWeight.BOLD, color=AZUL)


def fila(controles):
    # Row que baja de renglon cuando no caben los controles (ventana angosta)
    return ft.Row(controls=controles, wrap=True, spacing=15, run_spacing=15)


def contenedor(controles):
    # expand + scroll: si el contenido no cabe, aparece barra de desplazamiento
    return ft.Column(controls=controles, expand=True, scroll=ft.ScrollMode.AUTO, spacing=15)


def tarjeta(icono, valor, etiqueta, color):
    return ft.Container(
        width=230,
        height=110,
        bgcolor=color,
        border_radius=12,
        padding=16,
        content=ft.Row(
            controls=[
                ft.Icon(icono, size=42, color=BLANCO),
                ft.Column(
                    controls=[
                        ft.Text(str(valor), size=32, weight=ft.FontWeight.BOLD, color=BLANCO),
                        ft.Text(etiqueta, size=13, color=BLANCO),
                    ],
                    spacing=0,
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
            ],
            spacing=14,
        ),
    )


# Tablas

# Construye una tabla con encabezados nítidos y altura dinámica para textos largos
def crear_tabla(columnas, con_acciones=False):
    """DataTable vacia con los encabezados indicados; las filas se cargan con llenar_tabla."""
    encabezados = list(columnas) + (["Acciones"] if con_acciones else [])
    return ft.DataTable(
        columns=[ft.DataColumn(ft.Text(c, weight=ft.FontWeight.BOLD, color=AZUL)) for c in encabezados],
        rows=[],
        heading_row_color=TABLA_ENCABEZADO_BG,
        column_spacing=24,
        data_row_min_height=48,
        data_row_max_height=float("inf"),
        border=ft.Border.all(1, BORDE_SUAVE),
        border_radius=8,
        divider_thickness=1,
    )


# Carga los registros en la tabla y asigna los botones de acción si aplica
def llenar_tabla(tabla, filas, claves, acciones=None, color_fila=None, formato=None, anchos=None):
    """Llena la tabla con una lista de diccionarios.
    claves:     columnas a mostrar, en orden
    acciones:   funcion(fila) -> control (botones de editar/eliminar) para la ultima columna
    color_fila: funcion(fila) -> color de fondo o None
    formato:    {clave: funcion(valor) -> texto} para dar formato a una columna
    anchos:     {clave: ancho} para que los textos largos se partan en varias lineas"""
    formato = formato or {}
    anchos = anchos or {}
    nuevas = []
    for datos in filas:
        celdas = []
        for clave in claves:
            valor = datos[clave]
            if isinstance(valor, ft.Control):          # celdas con barra de progreso, etc.
                celdas.append(ft.DataCell(valor))
                continue
            if clave in formato:
                texto = formato[clave](valor)
            else:
                texto = "" if valor is None else mostrar(str(valor))
            ancho = anchos.get(clave)
            txt_kwargs = {"color": TEXTO}
            if ancho:
                txt_kwargs["width"] = ancho
            if texto and len(str(texto)) > 25:
                txt_kwargs["tooltip"] = str(texto)
            celdas.append(ft.DataCell(ft.Text(texto, **txt_kwargs)))
        if acciones is not None:
            celdas.append(ft.DataCell(acciones(datos)))
        color = color_fila(datos) if color_fila else None
        nuevas.append(ft.DataRow(cells=celdas, color=color))
    tabla.rows = nuevas


def acciones_fila(*botones):
    # Los botones None se omiten (por ejemplo, los que el rol no puede usar)
    return ft.Row(controls=[b for b in botones if b is not None], spacing=0, tight=True)


# Mensajes y validaciones

def mensaje(etiqueta, texto, ok):
    # Verde si la operacion salio bien, rojo si no
    etiqueta.value = texto
    etiqueta.color = VERDE if ok else ROJO


def entero_positivo(texto):
    """Convierte a int solo si es mayor que cero; si no, regresa None."""
    try:
        valor = int(texto)
    except (TypeError, ValueError):
        return None
    return valor if valor > 0 else None


def entero_no_negativo(texto):
    """Como entero_positivo, pero acepta el cero."""
    try:
        valor = int(texto)
    except (TypeError, ValueError):
        return None
    return valor if valor >= 0 else None


def fecha_valida(texto):
    try:
        datetime.strptime(texto, "%Y-%m-%d")
        return True
    except (TypeError, ValueError):
        return False


def a_fecha(texto):
    return datetime.strptime(texto, "%Y-%m-%d").date()


def nombre_dia(fecha):
    return DIAS_SEMANA[fecha.weekday()]


# Campo de fecha con calendario


class CampoFecha:
    """TextField de fecha (AAAA-MM-DD) con un boton que abre el calendario.
    Tambien se puede escribir la fecha a mano. Se agrega a la pantalla con .control"""

    def __init__(self, page, etiqueta, ancho=190):
        self.page = page
        self.campo = ft.TextField(label=etiqueta, width=ancho, hint_text="AAAA-MM-DD")
        self.control = ft.Row(
            controls=[
                self.campo,
                boton_icono(ft.Icons.CALENDAR_MONTH, "Elegir en el calendario", self._abrir),
            ],
            spacing=0,
            tight=True,
        )

    @property
    def value(self):
        return self.campo.value.strip() if self.campo.value else ""

    @value.setter
    def value(self, texto):
        self.campo.value = texto or ""

    def _abrir(self, e):
        selector = ft.DatePicker(
            first_date=datetime(2024, 1, 1),
            last_date=datetime(2035, 12, 31),
            on_change=self._elegida,
        )
        abrir_dialogo(self.page, selector)

    def _elegida(self, e):
        if e.control.value:
            self.campo.value = e.control.value.strftime("%Y-%m-%d")
            self.page.update()


# Confirmacion antes de eliminar (sin ventanas emergentes)

class Confirmacion:
    """Franja roja que pregunta antes de ejecutar una accion destructiva.
    Uso: confirmacion.pedir("Eliminar X?", funcion). La funcion solo corre si
    el usuario pulsa Si."""

    def __init__(self, page):
        self.page = page
        self.accion = None
        self.texto = ft.Text("", color=ROJO, weight=ft.FontWeight.BOLD)
        self.control = ft.Container(
            visible=False,
            bgcolor=FONDO_ROJO,
            border_radius=8,
            padding=10,
            content=ft.Row(
                controls=[
                    ft.Icon(ft.Icons.WARNING_AMBER, color=ROJO),
                    self.texto,
                    boton("Sí, continuar", ft.Icons.CHECK, self._confirmar, ROJO),
                    boton("Cancelar", ft.Icons.CLOSE, self._cancelar, GRIS),
                ],
                wrap=True,
            ),
        )

    def pedir(self, texto, accion):
        self.texto.value = texto
        self.accion = accion
        self.control.visible = True
        self.page.update()

    def _confirmar(self, e):
        accion = self.accion
        self._ocultar()
        if accion:
            accion()                  # la accion se encarga de llamar a page.update()

    def _cancelar(self, e):
        self._ocultar()
        self.page.update()

    def _ocultar(self):
        self.control.visible = False
        self.accion = None


# Exportacion a Excel / PDF

def botones_exportar(page, etiqueta, titulo, obtener):
    """Dos botones (Excel y PDF). obtener() debe regresar (columnas, filas) con
    lo que se ve en pantalla en ese momento."""

    def _exportar(formato):
        def manejar(e):
            try:
                columnas, filas = obtener()
                if not filas:
                    mensaje(etiqueta, "No hay datos para exportar.", False)
                else:
                    ruta = exportar(formato, titulo, columnas, filas)
                    mensaje(etiqueta, f"Reporte guardado en: {ruta}", True)
            except ImportError:
                mensaje(etiqueta, "Falta instalar las librerías: pip install openpyxl reportlab", False)
            except Exception as error:
                mensaje(etiqueta, f"No se pudo exportar: {error}", False)
            page.update()
        return manejar

    return ft.Row(
        controls=[
            boton("Excel", ft.Icons.TABLE_VIEW, _exportar("excel"), VERDE),
            boton("PDF", ft.Icons.PICTURE_AS_PDF, _exportar("pdf"), AZUL_MEDIO),
        ],
        spacing=10,
    )



# Seccion: seguridad


# Iteraciones de PBKDF2: lo suficiente para frenar fuerza bruta sin hacer lento el login
ITERACIONES = 120_000


# Genera un hash seguro con sal para guardar contraseñas en la base de datos
def crear_hash(password, sal=None):
    """Regresa 'pbkdf2_sha256$iteraciones$sal$hash'. La sal es aleatoria por usuario,
    asi dos usuarios con la misma contrasena no comparten hash."""
    sal = sal or os.urandom(16)
    resumen = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), sal, ITERACIONES)
    return f"pbkdf2_sha256${ITERACIONES}${sal.hex()}${resumen.hex()}"


# Comprueba si una contraseña coincide con el hash guardado
def verificar_password(password, almacenado):
    """Recalcula el hash con la sal guardada y lo compara en tiempo constante."""
    try:
        _, iteraciones, sal_hex, hash_hex = almacenado.split("$")
        resumen = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(sal_hex), int(iteraciones)
        )
    except (ValueError, AttributeError):
        return False
    return hmac.compare_digest(resumen.hex(), hash_hex)


# Secciones del sistema, en el orden en que aparecen en el menu
SECCIONES = ["Dashboard", "Practicas", "Horario", "Inventario", "Bitacora",
             "Incidencias", "Residentes", "Usuarios"]

TODAS_LAS_ACCIONES = {"ver", "crear", "editar", "eliminar", "mover"}

# Matriz de permisos: rol -> seccion -> acciones permitidas.
# Para cambiar quien puede hacer que, basta con editar este diccionario.
PERMISOS = {
    "Responsable": {seccion: set(TODAS_LAS_ACCIONES) for seccion in SECCIONES},
    "Docente": {
        "Dashboard": {"ver"},
        "Practicas": {"ver", "crear", "editar"},   # editar solo sus propias practicas
        "Horario": {"ver"},
        "Inventario": {"ver"},
        "Incidencias": {"ver", "crear"},
    },
    "Alumno": {
        "Dashboard": {"ver"},
        "Practicas": {"ver"},
        "Horario": {"ver"},
    },
    "Residente": {
        "Dashboard": {"ver"},
        "Horario": {"ver"},
        "Inventario": {"ver", "mover"},
        "Bitacora": {"ver"},
        "Incidencias": {"ver", "crear"},
        "Residentes": {"ver"},                      # ve solo su propio registro
    },
}


class Sesion:
    """Datos del usuario que inicio sesion. Se pasa a cada pantalla."""

    def __init__(self, id_usuario, nombre, rol, debe_cambiar_password=False):
        self.id_usuario = id_usuario
        self.nombre = nombre
        self.rol = rol
        self.debe_cambiar_password = debe_cambiar_password

    def puede(self, seccion, accion):
        return accion in PERMISOS.get(self.rol, {}).get(seccion, set())

    def secciones_visibles(self):
        return [s for s in SECCIONES if self.puede(s, "ver")]


# Seccion: importador

"""Importacion de inventario desde un archivo de Excel (.xlsx).

Este modulo solo lee, valida y clasifica las filas; no toca la base de datos ni la interfaz.
Acepta el mismo formato que genera el boton Excel del inventario, asi que se puede exportar,
corregir en Excel y volver a importar."""

CARPETA_PLANTILLAS = Path(__file__).parent / "plantillas"

CATEGORIAS = ["Vidrio", "Metal", "Porcelana", "Plastico", "Electrico", "Equipo", "Reactivo"]
ESTADOS = ["Bueno", "Regular", "Danado", "Caducado", "Agotado"]

# Nombres de encabezado aceptados (sin tildes ni mayusculas) -> campo interno
ENCABEZADOS = {
    "articulo": "nombre", "nombre": "nombre", "nombre del articulo": "nombre", "material": "nombre",
    "categoria": "categoria",
    "cantidad": "cantidad", "existencia": "cantidad", "existencias": "cantidad", "cant.": "cantidad",
    "estado": "estado",
    "caducidad": "fecha_caducidad", "fecha de caducidad": "fecha_caducidad", "fecha caducidad": "fecha_caducidad",
    "observaciones": "observaciones", "observacion": "observaciones", "notas": "observaciones",
}


def normalizar(texto):
    """Minusculas, sin tildes y sin espacios repetidos: 'Dañado ' -> 'danado'."""
    texto = unicodedata.normalize("NFD", str(texto).strip().lower())
    texto = "".join(c for c in texto if unicodedata.category(c) != "Mn")
    return " ".join(texto.split())


_CATEGORIAS_NORM = {normalizar(c): c for c in CATEGORIAS}
_ESTADOS_NORM = {normalizar(e): e for e in ESTADOS}


def _fecha(valor):
    """Fecha de la celda (datetime o texto AAAA-MM-DD / DD/MM/AAAA). None si esta vacia; ValueError si no se entiende."""
    if valor is None or str(valor).strip() == "":
        return None
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    texto = str(valor).strip()
    for formato in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(texto, formato).date()
        except ValueError:
            pass
    raise ValueError(f"fecha no valida '{texto}' (usa AAAA-MM-DD)")


def _entero(valor):
    """Cantidad entera >= 0. Vacio cuenta como 0; 5.0 se acepta como 5."""
    if valor is None or str(valor).strip() == "":
        return 0
    try:
        numero = float(str(valor).replace(",", "."))
    except ValueError:
        raise ValueError(f"cantidad no valida '{valor}'")
    if numero != int(numero) or numero < 0:
        raise ValueError(f"la cantidad debe ser un entero de 0 o mayor (dice '{valor}')")
    return int(numero)


def leer_inventario(ruta):
    """Lee el Excel y regresa (registros, errores, avisos).
    registros: filas validas [{fila, nombre, categoria, cantidad, estado, fecha_caducidad, observaciones}]
    errores:   [(numero de fila, motivo)]    avisos: [texto]"""
    from openpyxl import load_workbook

    libro = load_workbook(ruta, data_only=True, read_only=True)
    hoja = libro.active
    filas = list(hoja.iter_rows(values_only=True))
    libro.close()

    # La fila de encabezados no siempre es la primera (los reportes traen titulo arriba)
    indices, fila_enc = None, None
    for numero, fila in enumerate(filas[:20]):
        mapa = {}
        for columna, celda in enumerate(fila):
            campo = ENCABEZADOS.get(normalizar(celda)) if celda is not None else None
            if campo and campo not in mapa.values():
                mapa[columna] = campo
        if {"nombre", "categoria", "cantidad"} <= set(mapa.values()):
            indices, fila_enc = mapa, numero
            break
    if indices is None:
        raise ValueError("No encontre los encabezados. La primera tabla debe tener al menos: "
                         "Artículo, Categoría y Cantidad (descarga la plantilla para ver el formato).")

    registros, errores, avisos, vistos = [], [], [], {}
    for numero in range(fila_enc + 1, len(filas)):
        fila = filas[numero]
        datos = {campo: fila[col] if col < len(fila) else None for col, campo in indices.items()}
        if all(v is None or str(v).strip() == "" for v in datos.values()):
            continue                                     # renglon vacio
        n_excel = numero + 1                             # numero de fila tal como se ve en Excel
        try:
            nombre = str(datos.get("nombre") or "").strip()
            if not nombre:
                raise ValueError("falta el nombre del artículo")
            if len(nombre) > 120:
                raise ValueError("el nombre pasa de 120 caracteres")
            categoria = _CATEGORIAS_NORM.get(normalizar(datos.get("categoria") or ""))
            if categoria is None:
                raise ValueError(f"categoría no válida '{datos.get('categoria') or ''}' "
                                 f"(usa: {', '.join(CATEGORIAS)})")
            cantidad = _entero(datos.get("cantidad"))
            estado = None
            if datos.get("estado") not in (None, ""):
                estado = _ESTADOS_NORM.get(normalizar(datos["estado"]))
                if estado is None:
                    raise ValueError(f"estado no válido '{datos['estado']}' (usa: {', '.join(ESTADOS)})")
            caducidad = _fecha(datos.get("fecha_caducidad"))
            observaciones = str(datos.get("observaciones") or "").strip() or None
            if observaciones and len(observaciones) > 255:
                raise ValueError("las observaciones pasan de 255 caracteres")
        except ValueError as error:
            errores.append((n_excel, str(error)))
            continue

        clave = (nombre.lower(), categoria)
        if clave in vistos:
            # Mismo articulo repetido en el archivo: se suman las cantidades
            vistos[clave]["cantidad"] += cantidad
            avisos.append(f"Fila {n_excel}: '{nombre}' estaba repetido; se sumó su cantidad a la fila {vistos[clave]['fila']}.")
            continue
        registro = {"fila": n_excel, "nombre": nombre, "categoria": categoria, "cantidad": cantidad,
                    "estado": estado, "fecha_caducidad": caducidad, "observaciones": observaciones}
        vistos[clave] = registro
        registros.append(registro)
    return registros, errores, avisos


def clasificar(registros, inventario_actual):
    """Marca cada registro como 'nuevo', 'actualizar' o 'sin cambios' comparandolo con el inventario de la base.
    inventario_actual: lista de dicts de bd.listar_inventario()."""
    existentes = {(a["nombre"].lower(), a["categoria"]): a for a in inventario_actual}
    for r in registros:
        actual = existentes.get((r["nombre"].lower(), r["categoria"]))
        r["existente"] = actual
        if actual is None:
            r["accion"] = "nuevo"
            continue
        # Los campos vacios en el Excel no pisan lo que ya hay en la base
        cambia = (
            r["cantidad"] != actual["cantidad"]
            or (r["estado"] is not None and r["estado"] != actual["estado"])
            or (r["fecha_caducidad"] is not None and r["fecha_caducidad"] != actual["fecha_caducidad"])
            or (r["observaciones"] is not None and r["observaciones"] != actual["observaciones"])
        )
        r["accion"] = "actualizar" if cambia else "sin cambios"
    return registros


def crear_plantilla():
    """Genera plantillas/plantilla_inventario.xlsx con el formato esperado y regresa su ruta."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    CARPETA_PLANTILLAS.mkdir(exist_ok=True)
    libro = Workbook()
    hoja = libro.active
    hoja.title = "Inventario"
    hoja.append(["Artículo", "Categoría", "Cantidad", "Estado", "Caducidad", "Observaciones"])
    hoja.append(["Matraz Erlenmeyer 250 ml", "Vidrio", 20, "Bueno", None, None])
    hoja.append(["Ácido clorhídrico 1 M", "Reactivo", 5, "Bueno", "2027-03-01", "Frasco de 1 L"])
    for celda in hoja[1]:
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor="14185E")
    for letra, ancho in zip("ABCDEF", (36, 14, 10, 12, 14, 40)):
        hoja.column_dimensions[letra].width = ancho

    ayuda = libro.create_sheet("Instrucciones")
    for linea in [
        "Cómo llenar la hoja Inventario",
        "",
        "Obligatorias: Artículo, Categoría y Cantidad.",
        f"Categoría: {', '.join(CATEGORIAS)} (se aceptan con o sin tilde).",
        f"Estado (opcional): {', '.join(ESTADOS)}. Si lo dejas vacío, se usa Bueno (o Agotado si la cantidad es 0).",
        "Caducidad (opcional): fecha como AAAA-MM-DD o DD/MM/AAAA; solo tiene sentido en reactivos.",
        "Observaciones (opcional): texto libre.",
        "",
        "Si el artículo ya existe en el sistema (mismo nombre y categoría), se actualiza:",
        " - la cantidad se ajusta con una entrada o salida en la bitácora;",
        " - estado, caducidad y observaciones solo cambian si vienen llenos.",
        "El sistema muestra una vista previa y no guarda nada hasta que confirmes.",
    ]:
        ayuda.append([linea])
    ayuda["A1"].font = Font(bold=True, size=13)
    ayuda.column_dimensions["A"].width = 110
    ruta = CARPETA_PLANTILLAS / "plantilla_inventario.xlsx"
    libro.save(ruta)
    try:
        os.startfile(ruta)       # solo existe en Windows
    except (AttributeError, OSError):
        pass
    return ruta


# Seccion: reportes

BASE = Path(__file__).resolve().parent
ASSETS = BASE / "assets"
CARPETA_REPORTES = BASE / "reportes"

try:
    from config import APP_CONFIG as _APP_CONFIG
except ImportError:
    _APP_CONFIG = {}


def resolver_ruta(ruta_relativa, por_defecto):
    """Resuelve rutas relativas respecto a la raiz del proyecto."""
    ruta = Path(str(ruta_relativa or por_defecto))
    return ruta if ruta.is_absolute() else BASE / ruta


def ruta_asset_flet(ruta_configurada, por_defecto):
    """Devuelve la ruta relativa a assets/ para Flet, o la ruta completa si esta fuera."""
    ruta = resolver_ruta(ruta_configurada, por_defecto)
    try:
        return str(ruta.relative_to(ASSETS)).replace("\\", "/")
    except ValueError:
        return str(ruta)


LOGO = resolver_ruta(_APP_CONFIG.get("logo"), "assets/logo.png")
ICONO = resolver_ruta(_APP_CONFIG.get("icono"), "assets/icono.ico")
LOGO_UI = ruta_asset_flet(_APP_CONFIG.get("logo"), "assets/logo.png")
ICONO_UI = ruta_asset_flet(_APP_CONFIG.get("icono"), "assets/icono.ico")

INSTITUCION = _APP_CONFIG.get("institucion") or "Nombre de la Institucion"
AREA = _APP_CONFIG.get("area") or "Laboratorio de Quimica General"


def _ruta(titulo, extension):
    CARPETA_REPORTES.mkdir(exist_ok=True)
    base = "".join(c if c.isalnum() else "_" for c in titulo.lower())
    return CARPETA_REPORTES / f"{base}_{datetime.now():%Y%m%d_%H%M%S}.{extension}"


def _texto(valor):
    return "" if valor is None else mostrar(str(valor))


# Genera un archivo de Excel con formato y encabezados institucionales
def exportar_excel(titulo, columnas, filas):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    libro = Workbook()
    hoja = libro.active
    hoja.title = titulo[:30]
    hoja.append([f"{INSTITUCION} - {AREA}"])
    hoja.append([f"{titulo}  |  generado {datetime.now():%d/%m/%Y %H:%M}"])
    hoja.append([])
    hoja.append(list(columnas))
    for celda in hoja[4]:
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor=AZUL.lstrip("#"))
    hoja["A1"].font = Font(bold=True, size=13)
    for fila in filas:
        hoja.append([_texto(v) for v in fila])
    # Ancho de cada columna segun su contenido mas largo (con tope)
    for indice, columna in enumerate(columnas, start=1):
        mayor = max([len(_texto(columna))] + [len(_texto(f[indice - 1])) for f in filas])
        hoja.column_dimensions[hoja.cell(row=4, column=indice).column_letter].width = min(mayor + 2, 60)
    for fila in hoja.iter_rows(min_row=5):
        for celda in fila:
            celda.alignment = Alignment(wrap_text=True, vertical="top")
    hoja.freeze_panes = "A5"
    ruta = _ruta(titulo, "xlsx")
    libro.save(ruta)
    return ruta


# Genera un documento PDF en horizontal con diseño institucional
def exportar_pdf(titulo, columnas, filas):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    ruta = _ruta(titulo, "pdf")
    documento = SimpleDocTemplate(str(ruta), pagesize=landscape(A4), leftMargin=1.2 * cm, rightMargin=1.2 * cm,
                                  topMargin=1.2 * cm, bottomMargin=1.2 * cm, title=titulo)
    estilos = getSampleStyleSheet()
    celda = ParagraphStyle("celda", parent=estilos["Normal"], fontSize=8, leading=10)
    encabezado = ParagraphStyle("enc", parent=celda, textColor=colors.white, fontName="Helvetica-Bold")

    contenido = []
    if LOGO.exists():
        contenido.append(Image(str(LOGO), width=1.6 * cm, height=1.6 * cm, hAlign="LEFT"))
    contenido.append(Paragraph(f"<b>{INSTITUCION}</b> - {AREA}", estilos["Normal"]))
    contenido.append(Paragraph(f"<b>{escape(titulo)}</b> | generado {datetime.now():%d/%m/%Y %H:%M}", estilos["Normal"]))
    contenido.append(Spacer(1, 0.4 * cm))

    datos = [[Paragraph(escape(str(c)), encabezado) for c in columnas]]
    for fila in filas:
        datos.append([Paragraph(escape(_texto(v)), celda) for v in fila])
    tabla = Table(datos, repeatRows=1)
    tabla.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(AZUL)),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#EEF3FB")]),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#98B8E8")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    contenido.append(tabla)
    documento.build(contenido)
    return ruta


def exportar(formato, titulo, columnas, filas):
    """Genera el archivo, lo abre (en Windows) y regresa su ruta."""
    ruta = exportar_excel(titulo, columnas, filas) if formato == "excel" else exportar_pdf(titulo, columnas, filas)
    try:
        os.startfile(ruta)          # solo existe en Windows; en otros sistemas se omite
    except (AttributeError, OSError):
        pass
    return ruta


# Seccion: respaldo

CARPETA_RESPALDOS = Path(__file__).parent / "respaldos"


# Genera un archivo de respaldo .sql con toda la información de la base de datos
def respaldar(config):
    """Genera un archivo .sql con toda la base usando mysqldump.
    Regresa (ok, ruta o mensaje de error). config es DB_CONFIG."""
    CARPETA_RESPALDOS.mkdir(exist_ok=True)
    ruta = CARPETA_RESPALDOS / f"{config['database']}_{datetime.now():%Y%m%d_%H%M%S}.sql"

    # La contrasena viaja por variable de entorno para que no aparezca en la linea de comandos
    entorno = os.environ.copy()
    entorno["MYSQL_PWD"] = config["password"]
    comando = [
        "mysqldump",
        "-h", config["host"],
        "-P", str(config.get("port", 3306)),
        "-u", config["user"],
        "--single-transaction", "--routines", "--default-character-set=utf8mb4",
    ]
    ssl_ca = str(config.get("ssl_ca") or "").strip()
    if ssl_ca:
        comando.append(f"--ssl-ca={resolver_ruta(ssl_ca, ssl_ca)}")
    comando.append(config["database"])
    try:
        with open(ruta, "wb") as salida:
            resultado = subprocess.run(comando, stdout=salida, stderr=subprocess.PIPE, env=entorno)
    except FileNotFoundError:
        ruta.unlink(missing_ok=True)
        return False, "No se encontro mysqldump. Agrega la carpeta bin de MySQL a la variable PATH."
    if resultado.returncode != 0:
        ruta.unlink(missing_ok=True)
        return False, resultado.stderr.decode("utf-8", errors="replace").strip()[:200]
    return True, str(ruta)
