# pantallas_operacion.py
# Reune: dashboard, practicas y horario.

from datetime import date, timedelta

import flet as ft

import utilidades as t


# Seccion: dashboard


# Construye el panel principal con contadores, gráficas y alertas rápidas
def construir_dashboard(page, bd, sesion):
    # Cada vez que se abre el dashboard se ponen al dia los estados del inventario
    # (reactivos vencidos -> Caducado, existencia en cero -> Agotado)
    bd.actualizar_estados_automaticos()
    datos = bd.contadores_dashboard()

    ve_inventario = sesion.puede("Inventario", "ver")
    ve_incidencias = sesion.puede("Incidencias", "ver")
    ve_residentes = sesion.puede("Residentes", "ver")

    tarjetas = [
        t.tarjeta(ft.Icons.EVENT, datos["practicas_proximas"], "Prácticas por realizar", t.AZUL),
        t.tarjeta(ft.Icons.TODAY, datos["practicas_hoy"], "Prácticas hoy", t.AZUL_MEDIO),
    ]
    if ve_inventario:
        tarjetas.append(t.tarjeta(ft.Icons.HOURGLASS_BOTTOM, datos["por_caducar"], "Reactivos por caducar", "#C77700"))
        tarjetas.append(t.tarjeta(ft.Icons.WARNING_AMBER, datos["agotados_danados"], "Agotados o dañados", t.ROJO))
    if ve_incidencias:
        tarjetas.append(t.tarjeta(ft.Icons.REPORT_PROBLEM, datos["incidencias_abiertas"], "Incidencias abiertas", t.AZUL))
    if ve_residentes:
        tarjetas.append(t.tarjeta(ft.Icons.TIMER, datos["horas_residentes"], "Horas de residentes", t.VERDE))

    controles = [
        t.titulo_seccion(ft.Icons.DASHBOARD, "Dashboard"),
        ft.Row(controls=tarjetas, wrap=True, spacing=16, run_spacing=16),
    ]

    # --- Proximas practicas
    tabla_practicas = t.crear_tabla(["Fecha", "Horario", "Grupo", "Tema", "Docente"])
    proximas = bd.proximas_practicas()
    for p in proximas:
        p["fecha_dia"] = f"{t.mostrar(t.nombre_dia(p['fecha_programada']))[:3]} {p['fecha_programada']}"
        p["horario"] = f"{p['hora_inicio']}-{p['hora_fin']}"
    t.llenar_tabla(tabla_practicas, proximas, ["fecha_dia", "horario", "grupo", "tema", "docente"],
                   anchos={"tema": 240})
    controles.append(t.subtitulo("Próximas prácticas"))
    if proximas:
        controles.append(ft.Row(controls=[tabla_practicas], scroll=ft.ScrollMode.AUTO))
    else:
        controles.append(ft.Text("No hay prácticas programadas."))

    if ve_inventario:
        # --- Grafica de barras: existencias por categoria (barras hechas con Containers)
        categorias = bd.existencias_por_categoria()
        mayor = max([int(c["total"]) for c in categorias] + [1])
        barras = []
        for c in categorias:
            total = int(c["total"])
            barras.append(ft.Row(
                controls=[
                    ft.Text(c["categoria"], width=90),
                    ft.Container(width=max(4, int(total / mayor * 360)), height=18, bgcolor=t.AZUL_MEDIO, border_radius=4),
                    ft.Text(str(total)),
                ]
            ))
        controles.append(t.subtitulo("Existencias por categoría"))
        controles.append(ft.Column(controls=barras, spacing=6))

        # --- Alertas de inventario
        alertas = bd.alertas_inventario()
        limite = date.today() + timedelta(days=30)
        tabla_alertas = t.crear_tabla(["Artículo", "Categoría", "Cantidad", "Estado", "Caducidad"])
        t.llenar_tabla(
            tabla_alertas, alertas, ["nombre", "categoria", "cantidad", "estado", "fecha_caducidad"],
            color_fila=lambda a: t.FONDO_ROJO if a["estado"] in ("Caducado", "Dañado", "Agotado") else t.FONDO_AMBAR,
        )
        controles.append(t.subtitulo("Alertas de inventario"))
        if alertas:
            controles.append(ft.Row(controls=[tabla_alertas], scroll=ft.ScrollMode.AUTO))
            controles.append(ft.Text(f"Se muestran los primeros {len(alertas)}; el detalle está en Inventario (filtro Solo alertas).", size=12))
        else:
            controles.append(ft.Text("Sin alertas."))

    return t.contenedor(controles)


# Seccion: practicas



# Administra la agenda de prácticas de laboratorio y sus requerimientos de insumos
def construir_practicas(page, bd, sesion):
    puede_crear = sesion.puede("Practicas", "crear")
    puede_editar = sesion.puede("Practicas", "editar")
    puede_eliminar = sesion.puede("Practicas", "eliminar")
    es_docente = sesion.rol == "Docente"

    def es_mia(practica):
        # Un docente solo modifica sus propias practicas; los demas roles no tienen esa restriccion
        return (not es_docente) or practica["id_docente"] == sesion.id_usuario

    # Datos que se leen una sola vez al abrir la pantalla
    horarios = {h["id_horario"]: h for h in bd.listar_horario()}
    if es_docente:
        horarios = {k: h for k, h in horarios.items() if h["id_docente"] == sesion.id_usuario}

    edicion = {"id": None}          # id de la practica que se esta editando (None = alta nueva)
    lista = {"filas": []}           # filas que se muestran ahora (para exportar)
    insumos_de = {"practica": None}  # practica cuyo panel de insumos esta abierto

    lbl_msg = ft.Text("")
    confirmacion = t.Confirmacion(page)

    # Formulario de planeacion

    dd_horario = t.dropdown(
        "Grupo del horario (opcional)", 440,
        [(h["id_horario"], f"{h['clave']} | {h['carrera']} | {t.mostrar(h['dia'])} {h['hora_inicio']}-{h['hora_fin']}")
         for h in horarios.values()],
        ft.Icons.SCHEDULE,
    )
    dd_tipo = t.dropdown("Tipo de práctica", 220, ["Ordinaria", "Recuperacion"], ft.Icons.CATEGORY, "Ordinaria")
    tf_materia = ft.TextField(label="Materia", width=260, prefix_icon=ft.Icons.MENU_BOOK)
    dd_docente = t.dropdown("Docente", 300, [(d["id_usuario"], d["nombre"]) for d in bd.obtener_docentes()],
                            ft.Icons.PERSON)
    tf_grupo = ft.TextField(label="Grupo", width=180, prefix_icon=ft.Icons.GROUPS)
    campo_fecha = t.CampoFecha(page, "Fecha de la práctica", 190)
    dd_inicio = t.dropdown("Hora inicio", 140, t.HORAS, ft.Icons.ACCESS_TIME)
    dd_fin = t.dropdown("Hora fin", 140, t.HORAS, ft.Icons.ACCESS_TIME)
    tf_tema = ft.TextField(label="Tema o técnica", width=420, prefix_icon=ft.Icons.SCIENCE)

    if es_docente:
        # El docente agenda siempre a su nombre
        dd_docente.value = str(sesion.id_usuario)
        dd_docente.disabled = True

    def tema_segun_programa(mostrar_mensaje):
        """Busca en el programa semanal el tema que toca en la fecha para el grupo elegido."""
        if not dd_horario.value or not t.fecha_valida(campo_fecha.value):
            if mostrar_mensaje:
                t.mensaje(lbl_msg, "Elige un grupo del horario y una fecha válida para sugerir el tema.", False)
            return
        familia = horarios[int(dd_horario.value)]["familia"]
        info = bd.tema_programado(campo_fecha.value, familia)
        if info is None:
            if mostrar_mensaje:
                t.mensaje(lbl_msg, "El programa no tiene tema para esa semana.", False)
            return
        tf_tema.value = info["tema"]
        if mostrar_mensaje:
            t.mensaje(lbl_msg, f"Según el programa: {info['tema']}", True)

    # Autocompleta los campos del formulario al seleccionar una clase del horario
    def aplicar_horario(e):
        # Al elegir un grupo del horario se llenan materia, grupo, docente y horas
        h = horarios.get(int(dd_horario.value)) if dd_horario.value else None
        if h is None:
            return
        tf_materia.value = h["materia"]
        tf_grupo.value = h["clave"]
        dd_inicio.value = h["hora_inicio"]
        dd_fin.value = h["hora_fin"]
        if not es_docente:
            dd_docente.value = str(h["id_docente"])
        tema_segun_programa(False)
        page.update()

    t.al_elegir(dd_horario, aplicar_horario)

    def sugerir_tema(e):
        tema_segun_programa(True)
        page.update()

    def limpiar_formulario():
        edicion["id"] = None
        dd_horario.value = None
        dd_tipo.value = "Ordinaria"
        tf_materia.value = ""
        tf_grupo.value = ""
        campo_fecha.value = ""
        dd_inicio.value = None
        dd_fin.value = None
        tf_tema.value = ""
        if not es_docente:
            dd_docente.value = None
        btn_agendar.visible = True
        btn_guardar.visible = False
        btn_cancelar.visible = False

    # Valida los datos y registra o actualiza la práctica agendada
    def guardar(e):
        tipo, materia = dd_tipo.value, tf_materia.value.strip()
        grupo, tema = tf_grupo.value.strip(), tf_tema.value.strip() or None
        id_docente = int(dd_docente.value) if dd_docente.value else None
        fecha_txt = campo_fecha.value

        if not all([tipo, materia, id_docente, grupo, fecha_txt, dd_inicio.value, dd_fin.value]):
            t.mensaje(lbl_msg, "Completa tipo, materia, docente, grupo, fecha y horas.", False)
        elif not t.fecha_valida(fecha_txt):
            t.mensaje(lbl_msg, "La fecha debe tener formato AAAA-MM-DD.", False)
        elif t.a_fecha(fecha_txt).weekday() >= 5:
            t.mensaje(lbl_msg, "El laboratorio no opera sábados ni domingos.", False)
        elif dd_fin.value <= dd_inicio.value:
            t.mensaje(lbl_msg, "La hora de fin debe ser posterior a la de inicio.", False)
        else:
            fecha = t.a_fecha(fecha_txt)
            id_horario = int(dd_horario.value) if dd_horario.value else None
            familia = horarios[id_horario]["familia"] if id_horario else None
            error = None

            if id_horario and tipo == "Ordinaria" and t.nombre_dia(fecha) != horarios[id_horario]["dia"]:
                error = (f"Ese grupo tiene clase los {t.mostrar(horarios[id_horario]['dia'])} y la fecha elegida "
                         f"es {t.mostrar(t.nombre_dia(fecha))}.")
            if error is None and familia:
                info = bd.tema_programado(fecha_txt, familia)
                if info and info["tipo"] == "Suspension" and tipo == "Ordinaria":
                    error = "Esa semana está marcada como suspensión de prácticas en el programa."
                if info and not tema:
                    tema = info["tema"]
            if error is None:
                # Un solo laboratorio: dos practicas no pueden ocupar el mismo horario
                choques = bd.empalmes(fecha_txt, dd_inicio.value, dd_fin.value, edicion["id"] or 0)
                if choques:
                    c = choques[0]
                    error = f"El laboratorio ya está ocupado: {c['grupo']} de {c['hora_inicio']} a {c['hora_fin']}."

            if error:
                t.mensaje(lbl_msg, error, False)
            else:
                if edicion["id"] is None:
                    ok = bd.insertar_practica(tipo, materia, id_docente, grupo, fecha_txt, dd_inicio.value,
                                              dd_fin.value, tema, id_horario)
                    nuevo_id = bd.ultimo_id
                else:
                    ok = bd.actualizar_practica(edicion["id"], tipo, materia, id_docente, grupo, fecha_txt,
                                                dd_inicio.value, dd_fin.value, tema, id_horario)
                    nuevo_id = edicion["id"]
                if ok:
                    texto = "Práctica guardada. Agrega sus insumos en el panel de abajo."
                    if edicion["id"] is None and fecha < date.today() + timedelta(days=7):
                        texto += " Recuerda que las prácticas se proponen con una semana de anticipación."
                    t.mensaje(lbl_msg, texto, True)
                    limpiar_formulario()
                    recargar()
                    for fila in lista["filas"]:
                        if fila["id_practica"] == nuevo_id:
                            cargar_insumos(fila)
                else:
                    t.mensaje(lbl_msg, bd.ultimo_error or "No se pudo guardar la práctica.", False)
        page.update()

    def cancelar_edicion(e):
        limpiar_formulario()
        lbl_msg.value = ""
        page.update()

    btn_agendar = t.boton("Agendar práctica", ft.Icons.EVENT_AVAILABLE, guardar)
    btn_guardar = t.boton("Guardar cambios", ft.Icons.SAVE, guardar, t.VERDE)
    btn_cancelar = t.boton("Cancelar", ft.Icons.CLOSE, cancelar_edicion, t.GRIS)
    btn_guardar.visible = False
    btn_cancelar.visible = False

    # Carga la información de la práctica en el formulario para editarla
    def editar_fila(p):
        edicion["id"] = p["id_practica"]
        dd_tipo.value = p["tipo"]
        tf_materia.value = p["materia"]
        dd_docente.value = str(p["id_docente"])
        tf_grupo.value = p["grupo"]
        campo_fecha.value = str(p["fecha_programada"])
        dd_inicio.value = p["hora_inicio"]
        dd_fin.value = p["hora_fin"]
        tf_tema.value = p["tema"] or ""
        dd_horario.value = str(p["id_horario"]) if p["id_horario"] in horarios else None
        btn_agendar.visible = False
        btn_guardar.visible = True
        btn_cancelar.visible = True
        t.mensaje(lbl_msg, f"Editando la práctica de {p['grupo']} del {p['fecha_programada']}.", True)
        page.update()

    formulario = ft.Column(
        controls=[
            t.subtitulo("Agendar o editar práctica"),
            t.fila([dd_horario, ft.Text("Elegirlo llena materia, grupo, docente y horas.", size=12)]),
            t.fila([dd_tipo, tf_materia, dd_docente, tf_grupo]),
            t.fila([campo_fecha.control, dd_inicio, dd_fin, tf_tema,
                    t.boton("Sugerir tema", ft.Icons.LIGHTBULB, sugerir_tema, t.AZUL_MEDIO)]),
            t.fila([btn_agendar, btn_guardar, btn_cancelar]),
        ],
        spacing=15,
        visible=puede_crear,
    )

    # Listado con filtros

    tf_buscar = ft.TextField(label="Buscar (materia, grupo, docente, tema)", width=340, prefix_icon=ft.Icons.SEARCH)
    desde = t.CampoFecha(page, "Desde", 170)
    hasta = t.CampoFecha(page, "Hasta", 170)
    cb_mias = ft.Checkbox(label="Solo mis prácticas", value=False, visible=es_docente)

    tabla = t.crear_tabla(["Fecha", "Horario", "Grupo", "Materia", "Docente", "Tema", "Tipo", "Estado"],
                          con_acciones=True)

    def acciones(p):
        propia = puede_editar and es_mia(p)
        programada = p["estado"] == "Programada"
        return t.acciones_fila(
            t.boton_icono(ft.Icons.INVENTORY, "Insumos de la práctica", lambda e, p=p: cargar_insumos(p)),
            t.boton_icono(ft.Icons.EDIT, "Editar", lambda e, p=p: editar_fila(p)) if propia else None,
            t.boton_icono(ft.Icons.CHECK_CIRCLE, "Marcar como realizada",
                          lambda e, p=p: cambiar_estado(p, "Realizada"), t.VERDE) if propia and programada else None,
            t.boton_icono(ft.Icons.BLOCK, "Marcar como suspendida",
                          lambda e, p=p: cambiar_estado(p, "Suspendida"), "#C77700") if propia and programada else None,
            t.boton_icono(ft.Icons.RESTORE, "Volver a programada",
                          lambda e, p=p: cambiar_estado(p, "Programada")) if propia and not programada else None,
            t.boton_icono(ft.Icons.DELETE, "Eliminar", lambda e, p=p: pedir_borrar(p), t.ROJO) if puede_eliminar else None,
        )

    def color_fila(p):
        if p["estado"] == "Realizada":
            return t.FONDO_VERDE
        if p["estado"] == "Suspendida":
            return t.FONDO_GRIS
        return t.AZUL_FONDO if str(p["fecha_programada"]) == str(date.today()) else None

    # Consulta las prácticas en la base de datos y refresca la tabla
    def recargar():
        filas = bd.listar_practicas(
            texto=tf_buscar.value.strip() or None,
            desde=desde.value or None,
            hasta=hasta.value or None,
            id_docente=sesion.id_usuario if (es_docente and cb_mias.value) else None,
        )
        for p in filas:
            p["fecha_dia"] = f"{t.mostrar(t.nombre_dia(p['fecha_programada']))[:3]} {p['fecha_programada']}"
            p["horario"] = f"{p['hora_inicio']}-{p['hora_fin']}"
        lista["filas"] = filas
        t.llenar_tabla(tabla, filas, ["fecha_dia", "horario", "grupo", "materia", "docente", "tema", "tipo", "estado"],
                       acciones=acciones, color_fila=color_fila, anchos={"tema": 220, "docente": 170})

    def filtrar(e=None):
        recargar()
        page.update()

    def limpiar_filtros(e):
        tf_buscar.value = ""
        desde.value = ""
        hasta.value = ""
        cb_mias.value = False
        filtrar()

    tf_buscar.on_change = filtrar
    cb_mias.on_change = filtrar

    def cambiar_estado(p, estado):
        if bd.cambiar_estado_practica(p["id_practica"], estado):
            t.mensaje(lbl_msg, f"Práctica marcada como {estado.lower()}.", True)
            recargar()
        else:
            t.mensaje(lbl_msg, bd.ultimo_error, False)
        page.update()

    def pedir_borrar(p):
        confirmacion.pedir(
            f"Eliminar la práctica de {p['grupo']} del {p['fecha_programada']}? También se borran sus insumos.",
            lambda: borrar(p),
        )

    def borrar(p):
        if bd.eliminar_registro("practicas", p["id_practica"]):
            t.mensaje(lbl_msg, "Práctica eliminada.", True)
            if insumos_de["practica"] and insumos_de["practica"]["id_practica"] == p["id_practica"]:
                panel_insumos.visible = False
                insumos_de["practica"] = None
            recargar()
        else:
            t.mensaje(lbl_msg, bd.ultimo_error, False)
        page.update()

    def datos_exportar():
        columnas = ["Fecha", "Horario", "Grupo", "Materia", "Docente", "Tema", "Tipo", "Estado"]
        filas = [[p["fecha_programada"], p["horario"], p["grupo"], p["materia"], p["docente"], p["tema"],
                  p["tipo"], p["estado"]] for p in lista["filas"]]
        return columnas, filas

    # Panel de insumos de la practica seleccionada

    lbl_insumos = ft.Text("", size=16, weight=ft.FontWeight.BOLD, color=t.AZUL)
    lbl_resumen = ft.Text("")
    dd_insumo = t.dropdown("Material o reactivo", 420, icono=ft.Icons.INVENTORY_2, buscable=True)
    tf_cant_insumo = ft.TextField(label="Cantidad", width=120, prefix_icon=ft.Icons.NUMBERS)
    tabla_insumos = t.crear_tabla(["Artículo", "Categoría", "Requerida", "Existencia", "Disponibilidad"],
                                  con_acciones=True)
    fila_agregar = t.fila([dd_insumo, tf_cant_insumo,
                           t.boton("Agregar insumo", ft.Icons.ADD, lambda e: agregar_insumo(e), t.VERDE)])

    def disponibilidad(i):
        if i["estado"] == "Caducado":
            return "Caducado"
        if i["estado"] == "Danado":
            return "Danado"
        if i["fecha_caducidad"] and str(i["fecha_caducidad"]) < str(insumos_de["practica"]["fecha_programada"]):
            return "Caduca antes de la práctica"
        if i["cantidad_requerida"] > i["existencia"]:
            return f"Faltan {i['cantidad_requerida'] - i['existencia']}"
        return "Disponible"

    # Muestra los materiales solicitados para la práctica y su disponibilidad
    def recargar_insumos():
        p = insumos_de["practica"]
        filas = bd.listar_insumos(p["id_practica"])
        for i in filas:
            i["disponibilidad"] = disponibilidad(i)
        modificable = puede_editar and es_mia(p)
        t.llenar_tabla(
            tabla_insumos, filas, ["nombre", "categoria", "cantidad_requerida", "existencia", "disponibilidad"],
            acciones=lambda i: t.acciones_fila(
                t.boton_icono(ft.Icons.DELETE, "Quitar de la práctica", lambda e, i=i: quitar_insumo(i), t.ROJO)
                if modificable else None),
            color_fila=lambda i: None if i["disponibilidad"] == "Disponible" else t.FONDO_ROJO,
        )
        problemas = [i for i in filas if i["disponibilidad"] != "Disponible"]
        if not filas:
            lbl_resumen.value, lbl_resumen.color = "Esta práctica aún no tiene insumos capturados.", t.GRIS
        elif problemas:
            lbl_resumen.value, lbl_resumen.color = f"Atención: {len(problemas)} insumo(s) con problemas de disponibilidad.", t.ROJO
        else:
            lbl_resumen.value, lbl_resumen.color = "Todos los insumos están disponibles.", t.VERDE
        fila_agregar.visible = modificable

    # Despliega el panel de insumos correspondiente a la práctica seleccionada
    def cargar_insumos(p):
        insumos_de["practica"] = p
        lbl_insumos.value = f"Insumos de: {p['grupo']} | {p['fecha_programada']} | {p['tema'] or 'sin tema'}"
        # el equipo y mobiliario no se piden como insumo de practica
        articulos = [a for a in bd.listar_inventario() if a["categoria"] != "Equipo"]
        dd_insumo.options = t.crear_opciones(
            [(a["id_inventario"], f"{a['nombre']} ({a['categoria']}, existencia {a['cantidad']})") for a in articulos])
        dd_insumo.value = None
        recargar_insumos()
        panel_insumos.visible = True
        page.update()

    def agregar_insumo(e):
        cantidad = t.entero_positivo(tf_cant_insumo.value)
        if not dd_insumo.value:
            t.mensaje(lbl_msg, "Elige el material o reactivo.", False)
        elif cantidad is None:
            t.mensaje(lbl_msg, "La cantidad debe ser un entero mayor a cero.", False)
        elif bd.agregar_insumo(insumos_de["practica"]["id_practica"], int(dd_insumo.value), cantidad):
            t.mensaje(lbl_msg, "Insumo agregado.", True)
            tf_cant_insumo.value = ""
            recargar_insumos()
        else:
            t.mensaje(lbl_msg, bd.ultimo_error, False)
        page.update()

    def quitar_insumo(i):
        if bd.quitar_insumo(insumos_de["practica"]["id_practica"], i["id_inventario"]):
            t.mensaje(lbl_msg, "Insumo quitado de la práctica.", True)
            recargar_insumos()
        else:
            t.mensaje(lbl_msg, bd.ultimo_error, False)
        page.update()

    panel_insumos = ft.Container(
        visible=False,
        bgcolor=t.AZUL_FONDO,
        border_radius=10,
        padding=15,
        content=ft.Column(
            controls=[lbl_insumos, fila_agregar, lbl_resumen, ft.Row(controls=[tabla_insumos], scroll=ft.ScrollMode.AUTO)],
            spacing=12,
        ),
    )

    recargar()
    return t.contenedor([
        t.titulo_seccion(ft.Icons.SCIENCE, "Prácticas"),
        formulario,
        lbl_msg,
        confirmacion.control,
        ft.Divider(),
        t.subtitulo("Prácticas agendadas"),
        t.fila([tf_buscar, desde.control, hasta.control, cb_mias,
                t.boton("Filtrar", ft.Icons.FILTER_ALT, filtrar), t.boton("Limpiar", ft.Icons.CLEAR, limpiar_filtros, t.GRIS)]),
        t.botones_exportar(page, lbl_msg, "Prácticas agendadas", datos_exportar),
        ft.Row(controls=[tabla], scroll=ft.ScrollMode.AUTO),
        panel_insumos,
    ])


# Seccion: horario

# Colores suaves por familia de materia, para distinguirlas en el horario semanal
DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes"]
ANCHO_HORA = 80
ANCHO_CELDA = 150
ALTO_CELDA = 54


def _celda(contenido, ancho, color=None):
    return ft.Container(content=contenido, width=ancho, height=ALTO_CELDA, bgcolor=color,
                        border_radius=6, padding=6)


# Arma la cuadrícula visual de clases ordenadas por hora y día
def construir_cuadricula(horarios):
    """Horario semanal armado a mano con Rows y Containers: una fila por hora, una columna por dia."""
    # (dia, hora) -> (clase, es la primera hora del bloque)
    ocupadas = {}
    for h in horarios:
        inicio, fin = int(h["hora_inicio"][:2]), int(h["hora_fin"][:2])
        for hora in range(inicio, fin):
            ocupadas[(h["dia"], hora)] = (h, hora == inicio)

    encabezado = ft.Row(
        controls=[_celda(ft.Text("Hora", weight=ft.FontWeight.BOLD, color="#FFFFFF"), ANCHO_HORA, t.HEADER_BG)] +
                 [_celda(ft.Text(t.mostrar(d), weight=ft.FontWeight.BOLD, color="#FFFFFF"), ANCHO_CELDA, t.HEADER_BG) for d in DIAS],
        spacing=3,
    )
    renglones = [encabezado]
    for hora in range(7, 19):
        celdas = [_celda(ft.Text(f"{hora:02d}:00", color=t.TEXTO), ANCHO_HORA, t.AZUL_FONDO)]
        for dia in DIAS:
            if (dia, hora) not in ocupadas:
                celdas.append(_celda(None, ANCHO_CELDA, t.CELDA_VACIA))
                continue
            h, primera = ocupadas[(dia, hora)]
            color_texto_celda = "#FFFFFF" if t.ES_OSCURO else t.TEXTO
            if primera:    # primera hora del bloque: clave y carrera
                texto = ft.Column(
                    controls=[ft.Text(h["clave"], size=12, weight=ft.FontWeight.BOLD, color=color_texto_celda),
                              ft.Text(h["carrera"], size=10, color=color_texto_celda)],
                    spacing=0,
                )
            else:          # segunda hora del bloque: docente
                texto = ft.Text(h["docente"], size=10, color=color_texto_celda)
            celda = _celda(texto, ANCHO_CELDA, t.COLOR_FAMILIA[h["familia"]])
            celda.tooltip = f"{h['materia']} {h['clave']} | {h['carrera']} | {h['docente']} | {h['hora_inicio']}-{h['hora_fin']}"
            celdas.append(celda)
        renglones.append(ft.Row(controls=celdas, spacing=3))
    return ft.Column(controls=renglones, spacing=3)


# Pantalla principal del horario semanal y programa semestral de prácticas
def construir_horario(page, bd, sesion):
    puede_crear = sesion.puede("Horario", "crear")
    puede_editar = sesion.puede("Horario", "editar")
    puede_eliminar = sesion.puede("Horario", "eliminar")

    edicion = {"id": None}
    lista = {"filas": []}
    lbl_msg = ft.Text("")
    confirmacion = t.Confirmacion(page)

    grid = ft.Container()
    tabla = t.crear_tabla(["Día", "Horario", "Clave", "Materia", "Carrera", "Docente"],
                          con_acciones=puede_editar or puede_eliminar)
    tabla_programa = t.crear_tabla(["Semana", "Fechas"] + list(t.FAMILIAS.values()))

    # --- formulario (solo Responsable)
    dd_dia = t.dropdown("Día", 150, DIAS, ft.Icons.TODAY)
    dd_inicio = t.dropdown("Hora inicio", 140, t.HORAS, ft.Icons.ACCESS_TIME)
    dd_fin = t.dropdown("Hora fin", 140, t.HORAS, ft.Icons.ACCESS_TIME)
    tf_materia = ft.TextField(label="Materia", width=240, prefix_icon=ft.Icons.MENU_BOOK)
    tf_clave = ft.TextField(label="Clave y grupo (ej. INC 1025-A)", width=240, prefix_icon=ft.Icons.TAG)
    tf_carrera = ft.TextField(label="Carrera", width=240, prefix_icon=ft.Icons.SCHOOL)
    dd_familia = t.dropdown("Familia de materia", 240, list(t.FAMILIAS.items()), ft.Icons.CATEGORY)
    dd_docente = t.dropdown("Docente", 300, [(d["id_usuario"], d["nombre"]) for d in bd.obtener_docentes()],
                            ft.Icons.PERSON)

    def limpiar():
        edicion["id"] = None
        for campo in (dd_dia, dd_inicio, dd_fin, dd_familia, dd_docente):
            campo.value = None
        for campo in (tf_materia, tf_clave, tf_carrera):
            campo.value = ""
        btn_agregar.visible = True
        btn_guardar.visible = False
        btn_cancelar.visible = False

    # Valida los datos y registra o actualiza la práctica agendada
    # Valida y guarda o actualiza una clase en el horario
    def guardar(e):
        campos = [dd_dia.value, dd_inicio.value, dd_fin.value, tf_materia.value.strip(), tf_clave.value.strip(),
                  tf_carrera.value.strip(), dd_familia.value, dd_docente.value]
        if not all(campos):
            t.mensaje(lbl_msg, "Completa todos los campos del horario.", False)
        elif dd_fin.value <= dd_inicio.value:
            t.mensaje(lbl_msg, "La hora de fin debe ser posterior a la de inicio.", False)
        else:
            datos = (dd_dia.value, dd_inicio.value, dd_fin.value, tf_materia.value.strip(), tf_clave.value.strip(),
                     tf_carrera.value.strip(), dd_familia.value, int(dd_docente.value))
            if edicion["id"] is None:
                ok = bd.insertar_horario(*datos)
            else:
                ok = bd.actualizar_horario(edicion["id"], *datos)
            if ok:
                t.mensaje(lbl_msg, "Horario guardado.", True)
                limpiar()
                recargar()
            else:
                t.mensaje(lbl_msg, bd.ultimo_error, False)
        page.update()

    def cancelar(e):
        limpiar()
        lbl_msg.value = ""
        page.update()

    btn_agregar = t.boton("Agregar clase", ft.Icons.ADD, guardar, t.VERDE)
    btn_guardar = t.boton("Guardar cambios", ft.Icons.SAVE, guardar, t.VERDE)
    btn_cancelar = t.boton("Cancelar", ft.Icons.CLOSE, cancelar, t.GRIS)
    btn_guardar.visible = False
    btn_cancelar.visible = False

    def editar_fila(h):
        edicion["id"] = h["id_horario"]
        dd_dia.value = h["dia"]
        dd_inicio.value = h["hora_inicio"]
        dd_fin.value = h["hora_fin"]
        tf_materia.value = h["materia"]
        tf_clave.value = h["clave"]
        tf_carrera.value = h["carrera"]
        dd_familia.value = h["familia"]
        dd_docente.value = str(h["id_docente"])
        btn_agregar.visible = False
        btn_guardar.visible = True
        btn_cancelar.visible = True
        t.mensaje(lbl_msg, f"Editando {h['clave']} ({t.mostrar(h['dia'])}).", True)
        page.update()

    def pedir_borrar(h):
        confirmacion.pedir(f"Eliminar la clase {h['clave']} del {t.mostrar(h['dia'])}? Las prácticas ya agendadas se conservan.",
                           lambda: borrar(h))

    def borrar(h):
        if bd.eliminar_registro("horario_clases", h["id_horario"]):
            t.mensaje(lbl_msg, "Clase eliminada del horario.", True)
            recargar()
        else:
            t.mensaje(lbl_msg, bd.ultimo_error, False)
        page.update()

    def acciones(h):
        return t.acciones_fila(
            t.boton_icono(ft.Icons.EDIT, "Editar", lambda e, h=h: editar_fila(h)) if puede_editar else None,
            t.boton_icono(ft.Icons.DELETE, "Eliminar", lambda e, h=h: pedir_borrar(h), t.ROJO) if puede_eliminar else None,
        )

    # Consulta las prácticas en la base de datos y refresca la tabla
    # Consulta el horario y el programa semestral para refrescar la pantalla
    def recargar():
        horarios = bd.listar_horario()
        lista["filas"] = horarios
        grid.content = ft.Row(controls=[construir_cuadricula(horarios)], scroll=ft.ScrollMode.AUTO)
        for h in horarios:
            h["horas"] = f"{h['hora_inicio']}-{h['hora_fin']}"
        t.llenar_tabla(tabla, horarios, ["dia", "horas", "clave", "materia", "carrera", "docente"],
                       acciones=acciones if (puede_editar or puede_eliminar) else None,
                       anchos={"docente": 220})

        # Programa semanal: una fila por semana y una columna por familia de materia
        semanas = {}
        for r in bd.listar_programa():
            s = semanas.setdefault(r["semana"], {"semana": r["semana"], "fechas": f"{r['fecha_inicio']} a {r['fecha_fin']}",
                                                 "tipo": r["tipo"], **{f: "" for f in t.FAMILIAS}})
            if r["familia"] == "TODAS":           # semanas de suspension, recuperacion y cierre
                for f in t.FAMILIAS:
                    s[f] = r["tema"]
                s["tipo"] = r["tipo"]
            else:
                s[r["familia"]] = r["tema"] or ""
        filas = list(semanas.values())
        # las claves de familia se usan como claves de columna
        t.llenar_tabla(
            tabla_programa, filas, ["semana", "fechas"] + list(t.FAMILIAS),
            color_fila=lambda s: {"Suspension": t.FONDO_AMBAR, "Recuperacion": t.FONDO_VERDE,
                                  "Cierre": t.FONDO_GRIS}.get(s["tipo"]),
            anchos={f: 190 for f in t.FAMILIAS},
        )

    def datos_exportar():
        columnas = ["Día", "Horario", "Clave", "Materia", "Carrera", "Docente"]
        filas = [[h["dia"], h["horas"], h["clave"], h["materia"], h["carrera"], h["docente"]] for h in lista["filas"]]
        return columnas, filas

    leyenda = t.fila([
        ft.Row(controls=[ft.Container(width=14, height=14, bgcolor=t.COLOR_FAMILIA[f], border_radius=3),
                         ft.Text(nombre, size=12)], spacing=6)
        for f, nombre in t.FAMILIAS.items()
    ])

    formulario = ft.Column(
        controls=[
            t.subtitulo("Agregar o editar clase del horario"),
            t.fila([dd_dia, dd_inicio, dd_fin, tf_materia, tf_clave]),
            t.fila([tf_carrera, dd_familia, dd_docente, btn_agregar, btn_guardar, btn_cancelar]),
        ],
        spacing=15,
        visible=puede_crear or puede_editar,
    )

    recargar()
    return t.contenedor([
        t.titulo_seccion(ft.Icons.SCHEDULE, "Horario del laboratorio"),
        leyenda,
        grid,
        ft.Text("Las claves incompletas se muestran con '?': corrígelas con el botón de editar.", size=12),
        formulario,
        lbl_msg,
        confirmacion.control,
        ft.Divider(),
        t.subtitulo("Clases registradas"),
        t.botones_exportar(page, lbl_msg, "Horario del laboratorio", datos_exportar),
        ft.Row(controls=[tabla], scroll=ft.ScrollMode.AUTO),
        ft.Divider(),
        t.subtitulo("Programa semanal de prácticas"),
        ft.Text("Amarillo: suspensión. Verde: recuperación. Gris: cierre del periodo.", size=12),
        ft.Row(controls=[tabla_programa], scroll=ft.ScrollMode.AUTO),
    ])
