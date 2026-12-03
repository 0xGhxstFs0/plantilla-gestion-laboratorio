
# pantallas_inventario.py
# Reune: inventario, bitacora, incidencias, residentes y usuarios.

import os
from datetime import date, timedelta

import flet as ft

import utilidades as t


# Seccion: inventario


CATEGORIAS = ["Vidrio", "Metal", "Porcelana", "Plástico", "Eléctrico", "Equipo", "Reactivo"]
ESTADOS = ["Bueno", "Regular", "Dañado", "Caducado", "Agotado"]
LIMITE_PREVIA = 60     # filas de la vista previa de importacion
LIMITE_FILAS = 120    # filas dibujadas a la vez: con cientos de articulos la tabla de Flet se pone lenta


# Administra el catálogo de materiales y reactivos del laboratorio
def construir_inventario(page, bd, sesion):
    puede_crear = sesion.puede("Inventario", "crear")
    puede_editar = sesion.puede("Inventario", "editar")
    puede_eliminar = sesion.puede("Inventario", "eliminar")
    puede_mover = sesion.puede("Inventario", "mover")

    edicion = {"id": None}
    lista = {"filas": []}
    lbl_msg = ft.Text("")
    confirmacion = t.Confirmacion(page)

    # Formulario de alta y edicion de articulos

    tf_nombre = ft.TextField(label="Nombre del artículo", width=300, prefix_icon=ft.Icons.LABEL)
    dd_categoria = t.dropdown("Categoría", 190, CATEGORIAS, ft.Icons.CATEGORY)
    tf_cantidad = ft.TextField(label="Cantidad inicial", width=150, prefix_icon=ft.Icons.NUMBERS)
    dd_estado = t.dropdown("Estado", 170, ESTADOS, valor="Bueno")
    caducidad = t.CampoFecha(page, "Caducidad (opcional)", 200)
    tf_obs = ft.TextField(label="Observaciones", width=340, prefix_icon=ft.Icons.NOTES)

    def limpiar_formulario():
        edicion["id"] = None
        tf_nombre.value = ""
        dd_categoria.value = None
        tf_cantidad.value = ""
        tf_cantidad.disabled = False
        tf_cantidad.label = "Cantidad inicial"
        dd_estado.value = "Bueno"
        caducidad.value = ""
        tf_obs.value = ""
        btn_agregar.visible = puede_crear
        btn_guardar.visible = False
        btn_cancelar.visible = False

    def leer_formulario():
        """Valida los campos comunes. Regresa (datos, error)."""
        nombre = tf_nombre.value.strip()
        if not nombre or not dd_categoria.value or not dd_estado.value:
            return None, "Nombre, categoría y estado son obligatorios."
        if caducidad.value and not t.fecha_valida(caducidad.value):
            return None, "La caducidad debe tener formato AAAA-MM-DD."
        return (nombre, dd_categoria.value, dd_estado.value, caducidad.value or None, tf_obs.value.strip() or None), None

    # Valida y da de alta un nuevo artículo en la base de datos
    def agregar(e):
        datos, error = leer_formulario()
        cantidad = t.entero_no_negativo(tf_cantidad.value)
        if error:
            t.mensaje(lbl_msg, error, False)
        elif cantidad is None:
            t.mensaje(lbl_msg, "La cantidad debe ser un entero (0 o mayor).", False)
        else:
            nombre, categoria, estado, fecha_cad, obs = datos
            if bd.insertar_articulo(nombre, categoria, cantidad, estado, fecha_cad, obs, sesion.id_usuario):
                t.mensaje(lbl_msg, "Artículo agregado al inventario.", True)
                limpiar_formulario()
                recargar()
            else:
                t.mensaje(lbl_msg, bd.ultimo_error, False)
        page.update()

    # Guarda los cambios realizados al artículo seleccionado
    def guardar_cambios(e):
        datos, error = leer_formulario()
        if error:
            t.mensaje(lbl_msg, error, False)
        else:
            nombre, categoria, estado, fecha_cad, obs = datos
            if bd.actualizar_articulo(edicion["id"], nombre, categoria, estado, fecha_cad, obs):
                t.mensaje(lbl_msg, "Cambios guardados.", True)
                limpiar_formulario()
                recargar()
            else:
                t.mensaje(lbl_msg, bd.ultimo_error, False)
        page.update()

    def cancelar(e):
        limpiar_formulario()
        lbl_msg.value = ""
        page.update()

    btn_agregar = t.boton("Agregar artículo", ft.Icons.ADD, agregar, t.VERDE)
    btn_guardar = t.boton("Guardar cambios", ft.Icons.SAVE, guardar_cambios, t.VERDE)
    btn_cancelar = t.boton("Cancelar", ft.Icons.CLOSE, cancelar, t.GRIS)
    btn_agregar.visible = puede_crear
    btn_guardar.visible = False
    btn_cancelar.visible = False

    def editar_fila(a):
        edicion["id"] = a["id_inventario"]
        tf_nombre.value = a["nombre"]
        dd_categoria.value = a["categoria"]
        tf_cantidad.value = str(a["cantidad"])
        tf_cantidad.disabled = True          # la existencia solo cambia con movimientos
        tf_cantidad.label = "Existencia (usa movimientos)"
        dd_estado.value = a["estado"]
        caducidad.value = str(a["fecha_caducidad"]) if a["fecha_caducidad"] else ""
        tf_obs.value = a["observaciones"] or ""
        btn_agregar.visible = False
        btn_guardar.visible = True
        btn_cancelar.visible = True
        t.mensaje(lbl_msg, f"Editando: {a['nombre']}", True)
        page.update()

    formulario = ft.Column(
        controls=[
            t.subtitulo("Agregar o editar artículo"),
            t.fila([tf_nombre, dd_categoria, tf_cantidad, dd_estado]),
            t.fila([caducidad.control, tf_obs, btn_agregar, btn_guardar, btn_cancelar]),
        ],
        spacing=15,
        visible=puede_crear or puede_editar,
    )

    # Movimientos (entradas y salidas)

    dd_articulo = t.dropdown("Artículo", 380, icono=ft.Icons.INVENTORY_2, buscable=True)
    dd_mov = t.dropdown("Movimiento", 160, ["Entrada", "Salida"], ft.Icons.SWAP_VERT)
    tf_cant_mov = ft.TextField(label="Cantidad", width=130, prefix_icon=ft.Icons.NUMBERS)
    practicas_futuras = bd.listar_practicas(desde=str(date.today()))[:40]
    dd_practica = t.dropdown(
        "Práctica (opcional)", 360,
        [(p["id_practica"], f"{p['fecha_programada']} | {p['grupo']} | {p['tema'] or 'sin tema'}")
         for p in practicas_futuras],
        ft.Icons.SCIENCE,
    )
    tf_obs_mov = ft.TextField(label="Observación (opcional)", width=300, prefix_icon=ft.Icons.NOTES)

    # Registra una entrada o salida de material y actualiza las existencias
    def mover(e):
        cantidad = t.entero_positivo(tf_cant_mov.value)
        if not (dd_articulo.value and dd_mov.value):
            t.mensaje(lbl_msg, "Elige el artículo y el tipo de movimiento.", False)
        elif cantidad is None:
            t.mensaje(lbl_msg, "La cantidad del movimiento debe ser un entero mayor a cero.", False)
        else:
            # El responsable es quien inicio sesion: ya no se elige a mano
            ok = bd.registrar_movimiento(
                int(dd_articulo.value), sesion.id_usuario, dd_mov.value, cantidad,
                tf_obs_mov.value.strip() or None, int(dd_practica.value) if dd_practica.value else None,
            )
            if ok:
                t.mensaje(lbl_msg, "Movimiento registrado.", True)
                tf_cant_mov.value = ""
                tf_obs_mov.value = ""
                recargar()
            else:
                t.mensaje(lbl_msg, bd.ultimo_error, False)
        page.update()

    movimientos = ft.Column(
        controls=[
            t.subtitulo("Registrar entrada o salida"),
            t.fila([dd_articulo, dd_mov, tf_cant_mov, dd_practica, tf_obs_mov,
                    t.boton("Registrar", ft.Icons.SWAP_VERT, mover)]),
        ],
        spacing=15,
        visible=puede_mover,
    )

    # Tabla con busqueda y filtros

    tf_buscar = ft.TextField(label="Buscar artículo u observación", width=320, prefix_icon=ft.Icons.SEARCH)
    dd_filtro = t.dropdown("Filtrar categoría", 200, ["Todas"] + CATEGORIAS, ft.Icons.FILTER_ALT, "Todas")
    cb_alertas = ft.Checkbox(label="Solo alertas (caducados, agotados, dañados, por caducar)", value=False)
    lbl_total = ft.Text("", size=12)
    tabla = t.crear_tabla(["Artículo", "Categoría", "Cantidad", "Estado", "Caducidad", "Observaciones"],
                          con_acciones=puede_editar or puede_eliminar)

    def acciones(a):
        return t.acciones_fila(
            t.boton_icono(ft.Icons.EDIT, "Editar", lambda e, a=a: editar_fila(a)) if puede_editar else None,
            t.boton_icono(ft.Icons.DELETE, "Eliminar", lambda e, a=a: pedir_borrar(a), t.ROJO) if puede_eliminar else None,
        )

    def color_fila(a):
        # Rojo: no se puede usar. Ambar: requiere atencion pronto.
        if a["estado"] in ("Caducado", "Dañado", "Agotado"):
            return t.FONDO_ROJO
        por_caducar = a["fecha_caducidad"] is not None and a["fecha_caducidad"] <= date.today() + timedelta(days=30)
        if a["estado"] == "Regular" or por_caducar:
            return t.FONDO_AMBAR
        return None

    # Consulta los artículos registrados según los filtros y actualiza la tabla
    def recargar():
        categoria = dd_filtro.value if dd_filtro.value and dd_filtro.value != "Todas" else None
        filas = bd.listar_inventario(categoria, tf_buscar.value.strip() or None, cb_alertas.value)
        lista["filas"] = filas
        t.llenar_tabla(tabla, filas[:LIMITE_FILAS],
                       ["nombre", "categoria", "cantidad", "estado", "fecha_caducidad", "observaciones"],
                       acciones=acciones if (puede_editar or puede_eliminar) else None, color_fila=color_fila,
                       anchos={"nombre": 260, "observaciones": 280})
        lbl_total.value = f"{len(filas)} artículo(s) en la lista."
        if len(filas) > LIMITE_FILAS:
            lbl_total.value += f" Se muestran los primeros {LIMITE_FILAS}: usa la búsqueda o el filtro (el reporte incluye todos)."
        # el selector de movimientos siempre muestra el inventario completo
        dd_articulo.options = t.crear_opciones(
            [(a["id_inventario"], f"{a['nombre']} ({a['categoria']}, existencia {a['cantidad']})")
             for a in bd.listar_inventario()])

    def filtrar(e=None):
        recargar()
        page.update()

    tf_buscar.on_change = filtrar
    cb_alertas.on_change = filtrar
    t.al_elegir(dd_filtro, filtrar)

    def pedir_borrar(a):
        confirmacion.pedir(f"Eliminar '{a['nombre']}' del inventario?", lambda: borrar(a))

    def borrar(a):
        if bd.eliminar_registro("articulos", a["id_inventario"]):
            t.mensaje(lbl_msg, "Artículo eliminado.", True)
            recargar()
        else:
            # Si ya tiene movimientos no se borra para conservar el historial
            t.mensaje(lbl_msg, bd.ultimo_error + " Si ya no se usa, cambia su estado.", False)
        page.update()

    def datos_exportar():
        columnas = ["Artículo", "Categoría", "Cantidad", "Estado", "Caducidad", "Observaciones"]
        filas = [[a["nombre"], a["categoria"], a["cantidad"], a["estado"], a["fecha_caducidad"], a["observaciones"]]
                 for a in lista["filas"]]
        return columnas, filas

    # Importacion desde Excel: leer -> vista previa -> confirmar

    importacion = {"registros": [], "errores": [], "avisos": []}
    tf_ruta = ft.TextField(label="Archivo de Excel (.xlsx)", width=520, prefix_icon=ft.Icons.TABLE_VIEW,
                           hint_text="Elige un archivo o pega aquí su ruta completa")
    cb_actualizar = ft.Checkbox(label="Actualizar los artículos que ya existen", value=True)
    lbl_resumen_imp = ft.Text("", weight=ft.FontWeight.BOLD)
    lbl_avisos_imp = ft.Text("", size=12)
    tabla_imp = t.crear_tabla(["Fila", "Acción", "Artículo", "Categoría", "Cantidad", "Estado", "Caducidad"])
    tabla_err = t.crear_tabla(["Fila", "Motivo del error"])
    lbl_errores = ft.Text("Filas con error (se omiten al importar)", color=t.ROJO, weight=ft.FontWeight.BOLD)

    def descargar_plantilla(e):
        try:
            ruta = t.crear_plantilla()
            t.mensaje(lbl_msg, f"Plantilla guardada en: {ruta}", True)
        except ImportError:
            t.mensaje(lbl_msg, "Falta instalar openpyxl: pip install openpyxl", False)
        except Exception as error:
            t.mensaje(lbl_msg, f"No se pudo crear la plantilla: {error}", False)
        page.update()

    def mostrar_vista_previa():
        registros, errores = importacion["registros"], importacion["errores"]
        nuevos = [r for r in registros if r["accion"] == "nuevo"]
        cambios = [r for r in registros if r["accion"] == "actualizar"]
        iguales = [r for r in registros if r["accion"] == "sin cambios"]
        lbl_resumen_imp.value = (f"{len(nuevos)} nuevo(s), {len(cambios)} por actualizar, "
                                 f"{len(iguales)} sin cambios, {len(errores)} con error.")
        lbl_avisos_imp.value = "\n".join(importacion["avisos"][:5])

        filas = []
        for r in nuevos + cambios:
            actual = r["existente"]
            filas.append({
                "fila": r["fila"],
                "accion": "Nuevo" if r["accion"] == "nuevo" else "Actualizar",
                "nombre": r["nombre"],
                "categoria": r["categoria"],
                "cantidad": r["cantidad"] if actual is None else f"{actual['cantidad']} -> {r['cantidad']}",
                "estado": r["estado"] or "",
                "fecha_caducidad": r["fecha_caducidad"] or "",
                "es_nuevo": actual is None,
            })
        t.llenar_tabla(tabla_imp, filas[:LIMITE_PREVIA],
                       ["fila", "accion", "nombre", "categoria", "cantidad", "estado", "fecha_caducidad"],
                       color_fila=lambda f: t.FONDO_VERDE if f["es_nuevo"] else t.FONDO_AMBAR,
                       anchos={"nombre": 260})
        t.llenar_tabla(tabla_err, [{"fila": n, "motivo": m} for n, m in errores[:40]], ["fila", "motivo"],
                       color_fila=lambda f: t.FONDO_ROJO, anchos={"motivo": 520})
        tabla_imp.visible = bool(filas)
        tabla_err.visible = lbl_errores.visible = bool(errores)
        btn_aplicar.visible = bool(nuevos or cambios)
        if len(filas) > LIMITE_PREVIA:
            lbl_avisos_imp.value += f"\nSe muestran las primeras {LIMITE_PREVIA} filas con cambios; al aplicar se guardan todas."
        panel_imp.visible = True

    def leer_archivo(e=None):
        ruta = tf_ruta.value.strip().strip('"')
        if not ruta:
            t.mensaje(lbl_msg, "Elige un archivo de Excel o pega su ruta.", False)
        elif not ruta.lower().endswith(".xlsx") or not os.path.exists(ruta):
            t.mensaje(lbl_msg, "No encuentro ese archivo .xlsx. Revisa la ruta.", False)
        else:
            try:
                registros, errores, avisos = t.leer_inventario(ruta)
            except ImportError:
                t.mensaje(lbl_msg, "Falta instalar openpyxl: pip install openpyxl", False)
            except Exception as error:
                t.mensaje(lbl_msg, f"No se pudo leer el archivo: {error}", False)
            else:
                t.clasificar(registros, bd.listar_inventario())
                importacion.update(registros=registros, errores=errores, avisos=avisos)
                mostrar_vista_previa()
                t.mensaje(lbl_msg, "Revisa la vista previa y confirma para guardar.", True)
        page.update()

    async def elegir_archivo(e):
        try:
            archivos = await t.selector_de_archivos(page).pick_files(
                dialog_title="Elige el archivo de Excel",
                file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=["xlsx"],
            )
        except Exception as error:
            t.mensaje(lbl_msg, f"No se pudo abrir el selector ({error}). Pega la ruta del archivo en el campo.", False)
            page.update()
            return
        if archivos and archivos[0].path:
            tf_ruta.value = archivos[0].path
            leer_archivo()

    def cerrar_importacion(e=None):
        importacion.update(registros=[], errores=[], avisos=[])
        panel_imp.visible = False
        tf_ruta.value = ""
        page.update()

    def aplicar_importacion(e):
        pendientes = [r for r in importacion["registros"]
                      if r["accion"] == "nuevo" or (r["accion"] == "actualizar" and cb_actualizar.value)]
        if not pendientes:
            t.mensaje(lbl_msg, "No hay cambios que aplicar.", False)
        elif bd.aplicar_importacion(pendientes, sesion.id_usuario, cb_actualizar.value):
            t.mensaje(lbl_msg, f"Importación aplicada: {len(pendientes)} fila(s) guardadas.", True)
            importacion.update(registros=[], errores=[], avisos=[])
            panel_imp.visible = False
            tf_ruta.value = ""
            recargar()
        else:
            t.mensaje(lbl_msg, f"No se guardó nada. {bd.ultimo_error}", False)
        page.update()

    btn_aplicar = t.boton("Aplicar importación", ft.Icons.CHECK, aplicar_importacion, t.VERDE)
    btn_aplicar.visible = False
    panel_imp = ft.Container(
        visible=False, bgcolor=t.AZUL_FONDO, border_radius=10, padding=15,
        content=ft.Column(
            controls=[
                lbl_resumen_imp, lbl_avisos_imp, cb_actualizar,
                ft.Row(controls=[tabla_imp], scroll=ft.ScrollMode.AUTO),
                lbl_errores,
                ft.Row(controls=[tabla_err], scroll=ft.ScrollMode.AUTO),
                t.fila([btn_aplicar, t.boton("Cancelar", ft.Icons.CLOSE, cerrar_importacion, t.GRIS)]),
            ],
            spacing=12,
        ),
    )
    seccion_importar = ft.Column(
        controls=[
            t.subtitulo("Importar inventario desde Excel"),
            ft.Text("Sirve el mismo formato del reporte de Excel: exporta, corrige y vuelve a importar. "
                    "No se guarda nada hasta que confirmes la vista previa.", size=12),
            t.fila([
                t.boton("Descargar plantilla", ft.Icons.DOWNLOAD, descargar_plantilla, t.AZUL_MEDIO),
                t.boton("Elegir archivo", ft.Icons.FOLDER_OPEN, elegir_archivo),
                tf_ruta,
                t.boton("Leer archivo", ft.Icons.UPLOAD_FILE, leer_archivo, t.VERDE),
            ]),
            panel_imp,
        ],
        spacing=12,
        visible=puede_crear,
    )

    recargar()
    return t.contenedor([
        t.titulo_seccion(ft.Icons.INVENTORY_2, "Inventario"),
        formulario,
        movimientos,
        seccion_importar,
        lbl_msg,
        confirmacion.control,
        ft.Divider(),
        t.fila([tf_buscar, dd_filtro, cb_alertas]),
        t.fila([lbl_total, t.botones_exportar(page, lbl_msg, "Inventario del laboratorio", datos_exportar)]),
        ft.Row(controls=[tabla], scroll=ft.ScrollMode.AUTO),
    ])


# Seccion: bitacora


# Muestra el historial completo de entradas y salidas de material
def construir_bitacora(page, bd, sesion):
    """Historial de entradas y salidas del inventario (solo consulta y exportacion)."""
    lista = {"filas": []}
    lbl_msg = ft.Text("")

    tf_buscar = ft.TextField(label="Buscar artículo, responsable u observación", width=360, prefix_icon=ft.Icons.SEARCH)
    dd_tipo = t.dropdown("Tipo", 150, ["Todos", "Entrada", "Salida"], ft.Icons.SWAP_VERT, "Todos")
    desde = t.CampoFecha(page, "Desde", 170)
    hasta = t.CampoFecha(page, "Hasta", 170)
    lbl_total = ft.Text("", size=12)
    tabla = t.crear_tabla(["Fecha", "Tipo", "Artículo", "Categoría", "Cantidad", "Responsable", "Observación"])

    def recargar():
        tipo = dd_tipo.value if dd_tipo.value and dd_tipo.value != "Todos" else None
        filas = bd.listar_bitacora(tf_buscar.value.strip() or None, tipo, desde.value or None, hasta.value or None)
        lista["filas"] = filas
        t.llenar_tabla(
            tabla, filas, ["fecha", "tipo", "articulo", "categoria", "cantidad", "responsable", "observacion"],
            color_fila=lambda m: t.FONDO_VERDE if m["tipo"] == "Entrada" else t.FONDO_AMBAR,
            formato={"fecha": lambda v: str(v)[:16]},
            anchos={"articulo": 240, "observacion": 200},
        )
        lbl_total.value = f"{len(filas)} movimiento(s) (máximo 500, los más recientes)."

    def filtrar(e=None):
        recargar()
        page.update()

    def limpiar(e):
        tf_buscar.value = ""
        dd_tipo.value = "Todos"
        desde.value = ""
        hasta.value = ""
        filtrar()

    tf_buscar.on_change = filtrar
    t.al_elegir(dd_tipo, filtrar)

    def datos_exportar():
        columnas = ["Fecha", "Tipo", "Artículo", "Categoría", "Cantidad", "Responsable", "Observación"]
        filas = [[str(m["fecha"])[:16], m["tipo"], m["articulo"], m["categoria"], m["cantidad"], m["responsable"],
                  m["observacion"]] for m in lista["filas"]]
        return columnas, filas

    recargar()
    return t.contenedor([
        t.titulo_seccion(ft.Icons.RECEIPT_LONG, "Bitácora de movimientos"),
        t.fila([tf_buscar, dd_tipo, desde.control, hasta.control,
                t.boton("Filtrar", ft.Icons.FILTER_ALT, filtrar), t.boton("Limpiar", ft.Icons.CLEAR, limpiar, t.GRIS)]),
        t.fila([lbl_total, t.botones_exportar(page, lbl_msg, "Bitácora de movimientos", datos_exportar)]),
        lbl_msg,
        ft.Row(controls=[tabla], scroll=ft.ScrollMode.AUTO),
    ])


# Seccion: incidencias


TIPOS = ["Infraestructura", "Material", "Servicios", "Seguridad", "Otro"]

# Administra los reportes de desperfectos, daños a materiales o adeudos
def construir_incidencias(page, bd, sesion):
    puede_crear = sesion.puede("Incidencias", "crear")
    puede_editar = sesion.puede("Incidencias", "editar")
    puede_eliminar = sesion.puede("Incidencias", "eliminar")

    edicion = {"id": None}
    lista = {"filas": []}
    lbl_msg = ft.Text("")
    confirmacion = t.Confirmacion(page)

    # Formulario

    dd_tipo = t.dropdown("Tipo de incidencia", 210, TIPOS, ft.Icons.CATEGORY, "Otro")
    practicas = bd.listar_practicas()[:100]
    dd_practica = t.dropdown(
        "Práctica relacionada (opcional)", 400,
        [(p["id_practica"], f"{p['fecha_programada']} | {p['grupo']} | {p['tema'] or 'sin tema'}") for p in practicas],
        ft.Icons.SCIENCE,
    )
    dd_articulo = t.dropdown(
        "Material relacionado (opcional)", 400,
        [(a["id_inventario"], f"{a['nombre']} ({a['categoria']})") for a in bd.listar_inventario()],
        ft.Icons.INVENTORY_2, buscable=True,
    )
    tf_alumno = ft.TextField(label="Alumno responsable (si daño material)", width=320, prefix_icon=ft.Icons.PERSON)
    tf_cantidad = ft.TextField(label="Cantidad afectada", width=160, prefix_icon=ft.Icons.NUMBERS)
    tf_descripcion = ft.TextField(
        label="Descripción del problema (falta de gas, material roto, etc.)",
        width=700, multiline=True, min_lines=3, max_lines=5,
    )

    def limpiar_formulario():
        edicion["id"] = None
        dd_tipo.value = "Otro"
        dd_practica.value = None
        dd_articulo.value = None
        tf_alumno.value = ""
        tf_cantidad.value = ""
        tf_descripcion.value = ""
        btn_registrar.visible = puede_crear
        btn_guardar.visible = False
        btn_cancelar.visible = False

    def guardar(e):
        descripcion = tf_descripcion.value.strip()
        alumno = tf_alumno.value.strip() or None
        cantidad = t.entero_positivo(tf_cantidad.value) if tf_cantidad.value.strip() else None
        if not descripcion:
            t.mensaje(lbl_msg, "Describe el problema.", False)
        elif tf_cantidad.value.strip() and cantidad is None:
            t.mensaje(lbl_msg, "La cantidad afectada debe ser un entero mayor a cero.", False)
        elif alumno and (not dd_articulo.value or cantidad is None):
            # Si hay alumno responsable es un adeudo de material: se necesita saber que y cuanto
            t.mensaje(lbl_msg, "Para registrar un adeudo indica el material y la cantidad afectada.", False)
        else:
            id_practica = int(dd_practica.value) if dd_practica.value else None
            id_inventario = int(dd_articulo.value) if dd_articulo.value else None
            if edicion["id"] is None:
                ok = bd.insertar_incidencia(id_practica, id_inventario, sesion.id_usuario, dd_tipo.value,
                                            descripcion, alumno, cantidad)
            else:
                ok = bd.actualizar_incidencia(edicion["id"], id_practica, id_inventario, dd_tipo.value,
                                              descripcion, alumno, cantidad)
            if ok:
                t.mensaje(lbl_msg, "Incidencia guardada.", True)
                limpiar_formulario()
                recargar()
            else:
                t.mensaje(lbl_msg, bd.ultimo_error, False)
        page.update()

    def cancelar(e):
        limpiar_formulario()
        lbl_msg.value = ""
        page.update()

    btn_registrar = t.boton("Registrar incidencia", ft.Icons.REPORT, guardar, t.VERDE)
    btn_guardar = t.boton("Guardar cambios", ft.Icons.SAVE, guardar, t.VERDE)
    btn_cancelar = t.boton("Cancelar", ft.Icons.CLOSE, cancelar, t.GRIS)
    btn_registrar.visible = puede_crear
    btn_guardar.visible = False
    btn_cancelar.visible = False

    def editar_fila(i):
        edicion["id"] = i["id_incidencia"]
        dd_tipo.value = i["tipo"]
        dd_practica.value = str(i["id_practica"]) if i["id_practica"] else None
        dd_articulo.value = str(i["id_inventario"]) if i["id_inventario"] else None
        tf_alumno.value = i["alumno_responsable"] or ""
        tf_cantidad.value = str(i["cantidad_afectada"]) if i["cantidad_afectada"] else ""
        tf_descripcion.value = i["descripcion"]
        btn_registrar.visible = False
        btn_guardar.visible = True
        btn_cancelar.visible = True
        t.mensaje(lbl_msg, f"Editando la incidencia #{i['id_incidencia']}.", True)
        page.update()

    formulario = ft.Column(
        controls=[
            t.subtitulo("Registrar o editar incidencia"),
            t.fila([dd_tipo, dd_practica, dd_articulo]),
            t.fila([tf_alumno, tf_cantidad]),
            tf_descripcion,
            t.fila([btn_registrar, btn_guardar, btn_cancelar]),
        ],
        spacing=15,
        visible=puede_crear or puede_editar,
    )

    # Listado

    tf_buscar = ft.TextField(label="Buscar en descripción, alumno o material", width=360, prefix_icon=ft.Icons.SEARCH)
    dd_estado = t.dropdown("Estado", 160, ["Todas", "Abierta", "Resuelta"], ft.Icons.FILTER_ALT, "Todas")
    cb_adeudos = ft.Checkbox(label="Solo adeudos de alumnos", value=False)
    lbl_total = ft.Text("", size=12)
    hay_acciones = puede_editar or puede_eliminar
    tabla = t.crear_tabla(["Fecha", "Tipo", "Descripción", "Material", "Cant.", "Alumno", "Práctica", "Reportó", "Estado"],
                          con_acciones=hay_acciones)

    def acciones(i):
        abierta = i["estado"] == "Abierta"
        return t.acciones_fila(
            t.boton_icono(ft.Icons.CHECK_CIRCLE if abierta else ft.Icons.REPLAY,
                          "Marcar como resuelta" if abierta else "Reabrir",
                          lambda e, i=i: cambiar_estado(i, abierta), t.VERDE if abierta else t.GRIS) if puede_editar else None,
            t.boton_icono(ft.Icons.EDIT, "Editar", lambda e, i=i: editar_fila(i)) if puede_editar else None,
            t.boton_icono(ft.Icons.DELETE, "Eliminar", lambda e, i=i: pedir_borrar(i), t.ROJO) if puede_eliminar else None,
        )

    def recargar():
        estado = dd_estado.value if dd_estado.value and dd_estado.value != "Todas" else None
        filas = bd.listar_incidencias(estado, cb_adeudos.value, tf_buscar.value.strip() or None)
        lista["filas"] = filas
        t.llenar_tabla(
            tabla, filas,
            ["fecha_reporte", "tipo", "descripcion", "articulo", "cantidad_afectada", "alumno_responsable",
             "grupo_practica", "reporta", "estado"],
            acciones=acciones if hay_acciones else None,
            color_fila=lambda i: t.FONDO_AMBAR if i["estado"] == "Abierta" else t.FONDO_VERDE,
            formato={"fecha_reporte": lambda v: str(v)[:16]},
            anchos={"descripcion": 320, "articulo": 150, "reporta": 150},
        )
        abiertas = len([i for i in filas if i["estado"] == "Abierta"])
        lbl_total.value = f"{len(filas)} incidencia(s), {abiertas} abierta(s)."

    def filtrar(e=None):
        recargar()
        page.update()

    tf_buscar.on_change = filtrar
    cb_adeudos.on_change = filtrar
    t.al_elegir(dd_estado, filtrar)

    def cambiar_estado(i, resolver):
        if bd.cambiar_estado_incidencia(i["id_incidencia"], resolver):
            t.mensaje(lbl_msg, "Incidencia resuelta." if resolver else "Incidencia reabierta.", True)
            recargar()
        else:
            t.mensaje(lbl_msg, bd.ultimo_error, False)
        page.update()

    def pedir_borrar(i):
        confirmacion.pedir(f"Eliminar la incidencia #{i['id_incidencia']}?", lambda: borrar(i))

    def borrar(i):
        if bd.eliminar_registro("incidencias", i["id_incidencia"]):
            t.mensaje(lbl_msg, "Incidencia eliminada.", True)
            recargar()
        else:
            t.mensaje(lbl_msg, bd.ultimo_error, False)
        page.update()

    def datos_exportar():
        columnas = ["Fecha", "Tipo", "Descripción", "Material", "Cantidad", "Alumno", "Práctica", "Reportó", "Estado"]
        filas = [[str(i["fecha_reporte"])[:16], i["tipo"], i["descripcion"], i["articulo"], i["cantidad_afectada"],
                  i["alumno_responsable"], i["grupo_practica"], i["reporta"], i["estado"]] for i in lista["filas"]]
        return columnas, filas

    recargar()
    return t.contenedor([
        t.titulo_seccion(ft.Icons.REPORT_PROBLEM, "Incidencias"),
        formulario,
        lbl_msg,
        confirmacion.control,
        ft.Divider(),
        t.fila([tf_buscar, dd_estado, cb_adeudos]),
        t.fila([lbl_total, t.botones_exportar(page, lbl_msg, "Incidencias del laboratorio", datos_exportar)]),
        ft.Row(controls=[tabla], scroll=ft.ScrollMode.AUTO),
    ])


# Seccion: residentes


# Administra el control y avance de horas de los residentes de servicio
def construir_residentes(page, bd, sesion):
    puede_crear = sesion.puede("Residentes", "crear")
    puede_editar = sesion.puede("Residentes", "editar")
    puede_eliminar = sesion.puede("Residentes", "eliminar")
    solo_propio = sesion.rol == "Residente"      # el residente ve unicamente su registro

    edicion = {"id": None}
    lista = {"filas": []}
    lbl_msg = ft.Text("")
    confirmacion = t.Confirmacion(page)


    # Alta y edicion de residentes

    tf_nombre = ft.TextField(label="Nombre del residente", width=300, prefix_icon=ft.Icons.PERSON)
    usuarios_residentes = [u for u in bd.obtener_usuarios() if u["rol"] == "Residente"]
    dd_usuario = t.dropdown("Usuario del sistema (opcional)", 300,
                            [(u["id_usuario"], u["nombre"]) for u in usuarios_residentes], ft.Icons.BADGE)
    tf_actividad = ft.TextField(label="Actividad asignada", width=340, prefix_icon=ft.Icons.ASSIGNMENT)
    tf_meta = ft.TextField(label="Meta de horas", width=150, value="500", prefix_icon=ft.Icons.FLAG)

    def limpiar_formulario():
        edicion["id"] = None
        tf_nombre.value = ""
        dd_usuario.value = None
        tf_actividad.value = ""
        tf_meta.value = "500"
        btn_agregar.visible = puede_crear
        btn_guardar.visible = False
        btn_cancelar.visible = False

    def guardar(e):
        meta = t.entero_positivo(tf_meta.value)
        if not tf_nombre.value.strip():
            t.mensaje(lbl_msg, "El nombre es obligatorio.", False)
        elif meta is None:
            t.mensaje(lbl_msg, "La meta de horas debe ser un entero mayor a cero.", False)
        else:
            id_usuario = int(dd_usuario.value) if dd_usuario.value else None
            actividad = tf_actividad.value.strip() or None
            if edicion["id"] is None:
                ok = bd.insertar_residente(id_usuario, tf_nombre.value.strip(), actividad, meta)
            else:
                ok = bd.actualizar_residente(edicion["id"], id_usuario, tf_nombre.value.strip(), actividad, meta)
            if ok:
                t.mensaje(lbl_msg, "Residente guardado.", True)
                limpiar_formulario()
                recargar()
            else:
                t.mensaje(lbl_msg, bd.ultimo_error, False)
        page.update()

    def cancelar(e):
        limpiar_formulario()
        lbl_msg.value = ""
        page.update()

    btn_agregar = t.boton("Agregar residente", ft.Icons.PERSON_ADD, guardar, t.VERDE)
    btn_guardar = t.boton("Guardar cambios", ft.Icons.SAVE, guardar, t.VERDE)
    btn_cancelar = t.boton("Cancelar", ft.Icons.CLOSE, cancelar, t.GRIS)
    btn_agregar.visible = puede_crear
    btn_guardar.visible = False
    btn_cancelar.visible = False

    def editar_fila(r):
        edicion["id"] = r["id_residente"]
        tf_nombre.value = r["nombre"]
        dd_usuario.value = str(r["id_usuario"]) if r["id_usuario"] else None
        tf_actividad.value = r["actividad"] or ""
        tf_meta.value = str(r["meta_horas"])
        btn_agregar.visible = False
        btn_guardar.visible = True
        btn_cancelar.visible = True
        t.mensaje(lbl_msg, f"Editando a {r['nombre']}.", True)
        page.update()

    formulario = ft.Column(
        controls=[
            t.subtitulo("Agregar o editar residente"),
            t.fila([tf_nombre, dd_usuario, tf_actividad, tf_meta]),
            t.fila([btn_agregar, btn_guardar, btn_cancelar]),
        ],
        spacing=15,
        visible=puede_crear or puede_editar,
    )

    # Captura de horas

    dd_residente = t.dropdown("Residente", 300, icono=ft.Icons.PERSON)
    fecha_horas = t.CampoFecha(page, "Fecha", 190)
    tf_horas = ft.TextField(label="Horas", width=110, prefix_icon=ft.Icons.TIMER)
    tf_act_horas = ft.TextField(label="Actividad realizada", width=320, prefix_icon=ft.Icons.ASSIGNMENT)

    def sumar(e):
        horas = t.entero_positivo(tf_horas.value)
        fecha = fecha_horas.value or str(date.today())
        if not dd_residente.value:
            t.mensaje(lbl_msg, "Elige un residente.", False)
        elif horas is None:
            t.mensaje(lbl_msg, "Las horas deben ser un entero mayor a cero.", False)
        elif not t.fecha_valida(fecha):
            t.mensaje(lbl_msg, "La fecha debe tener formato AAAA-MM-DD.", False)
        elif bd.registrar_horas(int(dd_residente.value), fecha, horas, tf_act_horas.value.strip() or None):
            t.mensaje(lbl_msg, "Horas registradas.", True)
            tf_horas.value = ""
            tf_act_horas.value = ""
            recargar()
            if historial_de["id"] == int(dd_residente.value):
                recargar_historial()
        else:
            t.mensaje(lbl_msg, bd.ultimo_error, False)
        page.update()

    captura = ft.Column(
        controls=[
            t.subtitulo("Registrar horas"),
            t.fila([dd_residente, fecha_horas.control, tf_horas, tf_act_horas,
                    t.boton("Sumar horas", ft.Icons.MORE_TIME, sumar)]),
        ],
        spacing=15,
        visible=puede_editar,
    )

    # Tabla con barra de progreso e historial

    tabla = t.crear_tabla(["Residente", "Avance", "Actividad asignada"], con_acciones=True)
    historial_de = {"id": None}
    lbl_historial = ft.Text("", size=16, weight=ft.FontWeight.BOLD, color=t.AZUL)
    tabla_historial = t.crear_tabla(["Fecha", "Horas", "Actividad"])
    panel_historial = ft.Container(
        visible=False, bgcolor=t.AZUL_FONDO, border_radius=10, padding=15,
        content=ft.Column(controls=[lbl_historial, ft.Row(controls=[tabla_historial], scroll=ft.ScrollMode.AUTO)]),
    )

    def acciones(r):
        return t.acciones_fila(
            t.boton_icono(ft.Icons.HISTORY, "Ver historial de horas", lambda e, r=r: ver_historial(r)),
            t.boton_icono(ft.Icons.EDIT, "Editar", lambda e, r=r: editar_fila(r)) if puede_editar else None,
            t.boton_icono(ft.Icons.DELETE, "Eliminar", lambda e, r=r: pedir_borrar(r), t.ROJO) if puede_eliminar else None,
        )

    def recargar():
        filas = bd.listar_residentes(sesion.id_usuario if solo_propio else None)
        lista["filas"] = filas
        for r in filas:
            horas = int(r.get("horas_acumuladas") or 0)
            meta = int(r.get("meta_horas") or 500)
            avance = min(1.0, float(horas) / float(meta if meta > 0 else 1))
            # Esta celda es un control (barra + texto): llenar_tabla lo usa tal cual
            r["avance"] = ft.Row(
                controls=[
                    ft.ProgressBar(value=float(avance), width=150, color=t.VERDE, bgcolor=t.AZUL_CLARO),
                    ft.Text(f"{horas} / {meta} h ({int(avance * 100)}%)"),
                ],
                spacing=10,
            )
        t.llenar_tabla(tabla, filas, ["nombre", "avance", "actividad"], acciones=acciones,
                       anchos={"actividad": 260})
        dd_residente.options = t.crear_opciones([(r["id_residente"], r["nombre"]) for r in filas])

    def recargar_historial():
        filas = bd.listar_registro_horas(historial_de["id"])
        t.llenar_tabla(tabla_historial, filas, ["fecha", "horas", "actividad"], anchos={"actividad": 320})

    def ver_historial(r):
        historial_de["id"] = r["id_residente"]
        lbl_historial.value = f"Historial de horas: {r['nombre']}"
        recargar_historial()
        panel_historial.visible = True
        page.update()

    def pedir_borrar(r):
        confirmacion.pedir(f"Eliminar a {r['nombre']} y todo su historial de horas?", lambda: borrar(r))

    def borrar(r):
        if bd.eliminar_registro("residentes_control", r["id_residente"]):
            t.mensaje(lbl_msg, "Residente eliminado.", True)
            if historial_de["id"] == r["id_residente"]:
                panel_historial.visible = False
                historial_de["id"] = None
            recargar()
        else:
            t.mensaje(lbl_msg, bd.ultimo_error, False)
        page.update()

    def datos_exportar():
        columnas = ["Residente", "Horas acumuladas", "Meta de horas", "Avance", "Actividad asignada"]
        filas = [[r["nombre"], int(r.get("horas_acumuladas") or 0), int(r.get("meta_horas") or 500),
                  f"{int(min(1.0, float(r.get('horas_acumuladas') or 0) / float(r.get('meta_horas') or 1)) * 100)}%", r["actividad"]]
                 for r in lista["filas"]]
        return columnas, filas

    recargar()
    return t.contenedor([
        t.titulo_seccion(ft.Icons.PEOPLE, "Residentes"),
        formulario,
        captura,
        lbl_msg,
        confirmacion.control,
        ft.Divider(),
        t.botones_exportar(page, lbl_msg, "Horas de residentes", datos_exportar),
        ft.Row(controls=[tabla], scroll=ft.ScrollMode.AUTO),
        panel_historial,
    ])


# Seccion: usuarios (incluye pantalla de Cuenta)


ROLES = ["Responsable", "Docente", "Alumno", "Residente"]
PASSWORD_INICIAL = "Temporal2026"   # contrasena temporal para cuentas nuevas y restablecidas
MINIMO_CARACTERES = 8


# Permite a cualquier usuario cambiar su propia contraseña
def construir_cuenta(page, bd, sesion):
    """Cambio de contraseña del usuario que inicio sesion (disponible para todos los roles)."""
    lbl_msg = ft.Text("")
    tf_actual = ft.TextField(label="Contraseña actual", width=320, password=True, can_reveal_password=True,
                             prefix_icon=ft.Icons.LOCK)
    tf_nueva = ft.TextField(label="Contraseña nueva", width=320, password=True, can_reveal_password=True,
                            prefix_icon=ft.Icons.LOCK_OPEN)
    tf_confirmar = ft.TextField(label="Confirmar contraseña nueva", width=320, password=True,
                                can_reveal_password=True, prefix_icon=ft.Icons.LOCK_OPEN)

    def cambiar(e):
        almacenado = bd.obtener_hash(sesion.id_usuario)
        if not (tf_actual.value and tf_nueva.value and tf_confirmar.value):
            t.mensaje(lbl_msg, "Completa los tres campos.", False)
        elif not almacenado or not t.verificar_password(tf_actual.value, almacenado):
            t.mensaje(lbl_msg, "La contraseña actual no es correcta.", False)
        elif len(tf_nueva.value) < MINIMO_CARACTERES:
            t.mensaje(lbl_msg, f"La contraseña nueva debe tener al menos {MINIMO_CARACTERES} caracteres.", False)
        elif tf_nueva.value == tf_actual.value or tf_nueva.value == PASSWORD_INICIAL:
            t.mensaje(lbl_msg, "Elige una contraseña distinta a la actual y a la inicial.", False)
        elif tf_nueva.value != tf_confirmar.value:
            t.mensaje(lbl_msg, "La confirmación no coincide.", False)
        elif bd.cambiar_password(sesion.id_usuario, t.crear_hash(tf_nueva.value), False):
            sesion.debe_cambiar_password = False
            t.mensaje(lbl_msg, "Contraseña actualizada.", True)
            tf_actual.value = tf_nueva.value = tf_confirmar.value = ""
        else:
            t.mensaje(lbl_msg, bd.ultimo_error, False)
        page.update()

    aviso = ft.Container(
        visible=sesion.debe_cambiar_password,
        bgcolor=t.FONDO_AMBAR,
        border_radius=8,
        padding=12,
        content=ft.Text("Es tu primer ingreso o tu contraseña fue restablecida: cámbiala ahora."),
    )
    return t.contenedor([
        t.titulo_seccion(ft.Icons.ACCOUNT_CIRCLE, "Mi cuenta"),
        ft.Text(f"{sesion.nombre} | Rol: {sesion.rol}"),
        aviso,
        t.subtitulo("Cambiar contraseña"),
        tf_actual, tf_nueva, tf_confirmar,
        t.boton("Cambiar contraseña", ft.Icons.SAVE, cambiar, t.VERDE),
        lbl_msg,
    ])


# Permite al responsable administrar cuentas de usuarios y generar respaldos
def construir_usuarios(page, bd, sesion):
    """Administracion de cuentas (solo Responsable)."""
    edicion = {"id": None}
    lbl_msg = ft.Text("")
    confirmacion = t.Confirmacion(page)

    tf_nombre = ft.TextField(label="Nombre completo", width=320, prefix_icon=ft.Icons.PERSON)
    tf_usuario = ft.TextField(label="Usuario (para iniciar sesión)", width=240, prefix_icon=ft.Icons.BADGE)
    dd_rol = t.dropdown("Rol", 190, ROLES, ft.Icons.ADMIN_PANEL_SETTINGS)
    tf_password = ft.TextField(label=f"Contraseña inicial (vacío = {PASSWORD_INICIAL})", width=300, password=True,
                               can_reveal_password=True, prefix_icon=ft.Icons.LOCK)
    cb_activo = ft.Checkbox(label="Cuenta activa", value=True)
    tabla = t.crear_tabla(["Nombre", "Usuario", "Rol", "Activo"], con_acciones=True)

    def limpiar_formulario():
        edicion["id"] = None
        tf_nombre.value = ""
        tf_usuario.value = ""
        dd_rol.value = None
        tf_password.value = ""
        tf_password.visible = True
        cb_activo.value = True
        btn_agregar.visible = True
        btn_guardar.visible = False
        btn_cancelar.visible = False

    def guardar(e):
        nombre, usuario = tf_nombre.value.strip(), tf_usuario.value.strip().lower()
        if not nombre or not usuario or not dd_rol.value:
            t.mensaje(lbl_msg, "Nombre, usuario y rol son obligatorios.", False)
        elif edicion["id"] is None and tf_password.value and len(tf_password.value) < MINIMO_CARACTERES:
            t.mensaje(lbl_msg, f"La contraseña debe tener al menos {MINIMO_CARACTERES} caracteres.", False)
        elif edicion["id"] == sesion.id_usuario and (dd_rol.value != "Responsable" or not cb_activo.value):
            # Evita que el responsable se quite el acceso a si mismo
            t.mensaje(lbl_msg, "No puedes quitarte el rol de Responsable ni desactivar tu propia cuenta.", False)
        else:
            if edicion["id"] is None:
                ok = bd.insertar_usuario(nombre, usuario, dd_rol.value,
                                         t.crear_hash(tf_password.value or PASSWORD_INICIAL))
            else:
                ok = bd.actualizar_usuario(edicion["id"], nombre, usuario, dd_rol.value, 1 if cb_activo.value else 0)
            if ok:
                t.mensaje(lbl_msg, "Usuario guardado.", True)
                limpiar_formulario()
                recargar()
            else:
                t.mensaje(lbl_msg, bd.ultimo_error, False)
        page.update()

    def cancelar(e):
        limpiar_formulario()
        lbl_msg.value = ""
        page.update()

    btn_agregar = t.boton("Crear usuario", ft.Icons.PERSON_ADD, guardar, t.VERDE)
    btn_guardar = t.boton("Guardar cambios", ft.Icons.SAVE, guardar, t.VERDE)
    btn_cancelar = t.boton("Cancelar", ft.Icons.CLOSE, cancelar, t.GRIS)
    btn_guardar.visible = False
    btn_cancelar.visible = False

    def editar_fila(u):
        edicion["id"] = u["id_usuario"]
        tf_nombre.value = u["nombre"]
        tf_usuario.value = u["usuario"]
        dd_rol.value = u["rol"]
        cb_activo.value = bool(u["activo"])
        tf_password.visible = False          # la contrasena se cambia con el boton de restablecer
        btn_agregar.visible = False
        btn_guardar.visible = True
        btn_cancelar.visible = True
        t.mensaje(lbl_msg, f"Editando a {u['nombre']}.", True)
        page.update()

    def pedir_restablecer(u):
        confirmacion.pedir(
            f"Restablecer la contraseña de {u['nombre']} a la inicial? Tendrá que cambiarla al entrar.",
            lambda: restablecer(u),
        )

    def restablecer(u):
        if bd.cambiar_password(u["id_usuario"], t.crear_hash(PASSWORD_INICIAL), True):
            t.mensaje(lbl_msg, f"Contraseña de {u['nombre']} restablecida.", True)
        else:
            t.mensaje(lbl_msg, bd.ultimo_error, False)
        page.update()

    def pedir_borrar(u):
        if u["id_usuario"] == sesion.id_usuario:
            t.mensaje(lbl_msg, "No puedes eliminar tu propia cuenta.", False)
            page.update()
            return
        confirmacion.pedir(f"Eliminar la cuenta de {u['nombre']}?", lambda: borrar(u))

    def borrar(u):
        if bd.eliminar_registro("usuarios", u["id_usuario"]):
            t.mensaje(lbl_msg, "Usuario eliminado.", True)
            recargar()
        else:
            # Si ya tiene practicas o movimientos no se puede borrar: se desactiva
            t.mensaje(lbl_msg, bd.ultimo_error + " Desactiva la cuenta en lugar de eliminarla.", False)
        page.update()

    def acciones(u):
        return t.acciones_fila(
            t.boton_icono(ft.Icons.EDIT, "Editar", lambda e, u=u: editar_fila(u)),
            t.boton_icono(ft.Icons.KEY, "Restablecer contraseña", lambda e, u=u: pedir_restablecer(u), "#C77700"),
            t.boton_icono(ft.Icons.DELETE, "Eliminar", lambda e, u=u: pedir_borrar(u), t.ROJO),
        )

    def recargar():
        t.llenar_tabla(
            tabla, bd.listar_usuarios(), ["nombre", "usuario", "rol", "activo"], acciones=acciones,
            formato={"activo": lambda v: "Sí" if v else "No"},
            color_fila=lambda u: None if u["activo"] else t.FONDO_GRIS,
            anchos={"nombre": 260},
        )

    def hacer_respaldo(e):
        ok, resultado = t.respaldar(bd.config)
        t.mensaje(lbl_msg, f"Respaldo guardado en: {resultado}" if ok else f"No se pudo respaldar: {resultado}", ok)
        page.update()

    recargar()
    return t.contenedor([
        t.titulo_seccion(ft.Icons.MANAGE_ACCOUNTS, "Usuarios y respaldo"),
        t.subtitulo("Crear o editar usuario"),
        t.fila([tf_nombre, tf_usuario, dd_rol, tf_password, cb_activo]),
        t.fila([btn_agregar, btn_guardar, btn_cancelar]),
        lbl_msg,
        confirmacion.control,
        ft.Divider(),
        ft.Row(controls=[tabla], scroll=ft.ScrollMode.AUTO),
        ft.Divider(),
        t.subtitulo("Respaldo de la base de datos"),
        ft.Text("Genera un archivo .sql en la carpeta 'respaldos' (requiere mysqldump en el PATH).", size=12),
        t.boton("Respaldar ahora", ft.Icons.BACKUP, hacer_respaldo, t.AZUL_MEDIO),
    ])
