import asyncio
import traceback
from datetime import datetime

import flet as ft

import utilidades as t
from conexion_bd import ConexionBD
from pantallas_operacion import construir_dashboard, construir_practicas, construir_horario
from pantallas_inventario import (construir_inventario, construir_bitacora,
                                  construir_incidencias, construir_residentes,
                                  construir_usuarios, construir_cuenta)


# Pantalla de inicio de sesion


def construir_login(page, bd, al_ingresar, al_cambiar_tema=None):
    """Pantalla de inicio de sesion. Si las credenciales son correctas llama a
    al_ingresar(sesion) para que main.py arme la aplicacion."""
    lbl_msg = ft.Text("", size=13)
    tf_usuario = ft.TextField(label="Usuario", width=320, prefix_icon=ft.Icons.PERSON, autofocus=True)
    tf_password = ft.TextField(label="Contraseña", width=320, prefix_icon=ft.Icons.LOCK,
                               password=True, can_reveal_password=True)

    # Valida los datos ingresados e intenta iniciar sesión
    def entrar(e):
        if not tf_usuario.value.strip() or not tf_password.value:
            t.mensaje(lbl_msg, "Escribe tu usuario y contraseña.", False)
            page.update()
            return
        datos = bd.autenticar(tf_usuario.value.strip(), tf_password.value)
        if datos is None:
            # si la BD no responde, ultimo_error lo explica; si no, fue contraseña incorrecta
            t.mensaje(lbl_msg, bd.ultimo_error or "Usuario o contraseña incorrectos.", False)
            tf_password.value = ""
            page.update()
            return
        al_ingresar(t.Sesion(datos["id_usuario"], datos["nombre"], datos["rol"],
                           bool(datos["debe_cambiar_password"])))

    # Enter en el campo de contrasena equivale a pulsar el boton
    tf_password.on_submit = entrar
    tf_usuario.on_submit = entrar

    # Boton de alternar tema en el login
    fila_tema = ft.Row(
        controls=[
            ft.IconButton(
                icon=ft.Icons.LIGHT_MODE if t.ES_OSCURO else ft.Icons.DARK_MODE,
                tooltip="Cambiar a modo claro" if t.ES_OSCURO else "Cambiar a modo oscuro",
                icon_color=t.AZUL,
                on_click=lambda e: al_cambiar_tema() if al_cambiar_tema else None,
            )
        ],
        alignment=ft.MainAxisAlignment.END,
    ) if al_cambiar_tema else ft.Container()

    # Contenedor con el diseño y campos del formulario de acceso
    tarjeta = ft.Container(
        width=420,
        padding=30,
        border_radius=16,
        bgcolor=t.AZUL_FONDO,
        content=ft.Column(
            controls=[
                fila_tema,
                ft.Container(
                    content=ft.Image(src=t.LOGO_UI, height=110),
                    bgcolor="#FFFFFF",
                    border_radius=60,
                    padding=4,
                ),
                ft.Text(t.AREA, size=20, weight=ft.FontWeight.BOLD, color=t.AZUL),
                ft.Text(t.INSTITUCION, size=13, color=t.GRIS),
                tf_usuario,
                tf_password,
                t.boton("Entrar", ft.Icons.LOGIN, entrar),
                lbl_msg,
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=14,
        ),
    )
    # El Container centra la tarjeta en vertical y el Row (que ocupa todo el ancho) en horizontal
    return ft.Container(
        expand=True,
        alignment=ft.Alignment.CENTER,
        content=ft.Row(controls=[tarjeta], alignment=ft.MainAxisAlignment.CENTER),
    )

# Una sola instancia de la clase de conexion para toda la aplicacion
bd = ConexionBD()

# Nombres en español escritos a mano: strftime depende del locale de Windows
DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]

# Seccion -> (etiqueta, icono normal, icono seleccionado, funcion que arma la pantalla)
SECCIONES_INFO = {
    "Dashboard": ("Dashboard", ft.Icons.DASHBOARD_OUTLINED, ft.Icons.DASHBOARD, construir_dashboard),
    "Practicas": ("Prácticas", ft.Icons.SCIENCE_OUTLINED, ft.Icons.SCIENCE, construir_practicas),
    "Horario": ("Horario", ft.Icons.SCHEDULE_OUTLINED, ft.Icons.SCHEDULE, construir_horario),
    "Inventario": ("Inventario", ft.Icons.INVENTORY_2_OUTLINED, ft.Icons.INVENTORY_2, construir_inventario),
    "Bitacora": ("Bitácora", ft.Icons.RECEIPT_LONG_OUTLINED, ft.Icons.RECEIPT_LONG, construir_bitacora),
    "Incidencias": ("Incidencias", ft.Icons.REPORT_PROBLEM_OUTLINED, ft.Icons.REPORT_PROBLEM, construir_incidencias),
    "Residentes": ("Residentes", ft.Icons.PEOPLE_OUTLINE, ft.Icons.PEOPLE, construir_residentes),
    "Usuarios": ("Usuarios", ft.Icons.MANAGE_ACCOUNTS_OUTLINED, ft.Icons.MANAGE_ACCOUNTS, construir_usuarios),
}


# Punto de entrada de la interfaz gráfica y configuración de la ventana principal
def main(page: ft.Page):
    page.title = f"Gestion - {t.AREA}"
    page.window.width = 1200
    page.window.height = 780
    # La ruta parte de assets_dir (ver ft.run). En Windows el icono de ventana requiere formato .ico
    page.window.icon = t.ICONO_UI
    page.padding = 0
    # Sin esto el contenedor raiz se encoge al ancho de su contenido y el login queda pegado a la izquierda
    page.horizontal_alignment = ft.CrossAxisAlignment.STRETCH
    # Carga la preferencia de tema guardada (claro u oscuro) y la aplica a la ventana
    t.cargar_preferencia_tema(page)
    t.aplicar_tema(page)

    # Contenedor raiz: aqui se pinta el login o la aplicacion, segun haya sesion
    raiz = ft.Container(expand=True)
    page.add(raiz)

    # Cada sesion tiene su propio reloj; al cambiar el token el reloj anterior termina
    reloj = {"token": 0}

    # Alterna el tema desde la pantalla de login y la redibuja
    def alternar_tema_login():
        t.guardar_preferencia_tema(page, not t.ES_OSCURO)
        t.aplicar_tema(page, t.ES_OSCURO)
        mostrar_login()

    # Muestra la pantalla de acceso en la ventana
    def mostrar_login():
        reloj["token"] += 1
        raiz.content = construir_login(page, bd, iniciar_app, alternar_tema_login)
        page.update()

    # Prepara el panel principal con el menú y los datos del usuario que inició sesión
    def iniciar_app(sesion, seccion_inicial=0, en_cuenta=False):
        reloj["token"] += 1
        token = reloj["token"]
        area_contenido = ft.Container(expand=True, padding=20)
        visibles = sesion.secciones_visibles()

        # Guarda la sección que se está viendo para no reiniciar al cambiar de tema
        seccion_activa = {"indice": seccion_inicial, "en_cuenta": en_cuenta}

        # Encabezado: logo, titulo, usuario, reloj y fecha

        lbl_hora = ft.Text("--:--:--", size=26, weight=ft.FontWeight.BOLD, color="#FFFFFF")
        lbl_fecha = ft.Text("", size=13, color=t.AZUL_CLARO)

        async def actualizar_reloj():
            # Corre como tarea asincrona para no congelar la interfaz con un sleep
            while reloj["token"] == token:
                ahora = datetime.now()
                lbl_hora.value = ahora.strftime("%H:%M:%S")
                lbl_fecha.value = f"{DIAS[ahora.weekday()]}, {ahora.day} de {MESES[ahora.month - 1]} de {ahora.year}"
                try:
                    # update() sobre cada texto: no se redibuja toda la pagina cada segundo
                    lbl_hora.update()
                    lbl_fecha.update()
                except Exception:
                    break       # la ventana se cerro o se cambio de sesion
                # Se espera lo que falta para el siguiente segundo exacto (el segundero no se desfasa)
                await asyncio.sleep(1 - ahora.microsecond / 1_000_000)

        # El logo va sobre fondo blanco para conservar el contraste del icono
        logo = ft.Container(content=ft.Image(src=t.LOGO_UI, height=52), bgcolor="#FFFFFF",
                            border_radius=30, padding=2)

        # Alterna entre modo claro y modo oscuro conservando la pantalla actual
        def alternar_tema_app():
            t.guardar_preferencia_tema(page, not t.ES_OSCURO)
            t.aplicar_tema(page, t.ES_OSCURO)
            iniciar_app(
                sesion,
                seccion_inicial=seccion_activa["indice"],
                en_cuenta=seccion_activa["en_cuenta"],
            )

        encabezado = ft.Container(
            bgcolor=t.HEADER_BG,
            padding=12,
            content=ft.Row(
                controls=[
                    logo,
                    ft.Column(
                        controls=[
                            ft.Text(t.AREA, size=18, weight=ft.FontWeight.BOLD, color="#FFFFFF"),
                            ft.Text(t.INSTITUCION, size=12, color=t.AZUL_CLARO),
                        ],
                        spacing=0,
                    ),
                    ft.Container(expand=True),    # empuja lo demas hacia la derecha
                    ft.Column(
                        controls=[ft.Text(sesion.nombre, size=13, color="#FFFFFF"),
                                  ft.Text(sesion.rol, size=11, color=t.AZUL_CLARO)],
                        spacing=0,
                        horizontal_alignment=ft.CrossAxisAlignment.END,
                    ),
                    t.boton_icono(ft.Icons.ACCOUNT_CIRCLE, "Mi cuenta", lambda e: abrir_cuenta(), "#FFFFFF"),
                    t.boton_icono(
                        ft.Icons.LIGHT_MODE if t.ES_OSCURO else ft.Icons.DARK_MODE,
                        "Cambiar a modo claro" if t.ES_OSCURO else "Cambiar a modo oscuro",
                        lambda e: alternar_tema_app(),
                        "#FFFFFF",
                    ),
                    t.boton_icono(ft.Icons.LOGOUT, "Cerrar sesión", lambda e: mostrar_login(), "#FFFFFF"),
                    ft.Icon(ft.Icons.ACCESS_TIME, size=28, color=t.AZUL_CLARO),
                    ft.Column(controls=[lbl_hora, lbl_fecha], spacing=0,
                              horizontal_alignment=ft.CrossAxisAlignment.END),
                ],
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
        )
        franja = ft.Container(height=3, bgcolor=t.VERDE)    # franja de acento bajo el encabezado

        # Navegacion: solo aparecen las secciones que el rol puede ver

        # Dibuja la vista elegida dentro del área central de trabajo
        def pintar(construir):
            # Si construir la pantalla falla o hay error de conexion, se informa en la interfaz
            try:
                contenido = construir(page, bd, sesion)
                if bd.ultimo_error:
                    aviso = ft.Container(
                        bgcolor=t.FONDO_ROJO,
                        border_radius=8,
                        padding=10,
                        content=ft.Row(
                            controls=[
                                ft.Icon(ft.Icons.ERROR_OUTLINE, color=t.ROJO, size=20),
                                ft.Text(bd.ultimo_error, color=t.ROJO, expand=True),
                            ],
                            spacing=8,
                        ),
                    )
                    area_contenido.content = ft.Column(controls=[aviso, contenido], spacing=10, expand=True)
                else:
                    area_contenido.content = contenido
            except Exception:
                area_contenido.content = ft.Column(
                    controls=[ft.Text(traceback.format_exc(), selectable=True)], scroll=ft.ScrollMode.AUTO)
            page.update()

        # Cambia de pantalla según la opción seleccionada en el menú
        def mostrar_seccion(indice):
            seccion_activa["indice"] = indice
            seccion_activa["en_cuenta"] = False
            rail.selected_index = indice
            area_contenido.content = ft.Container(
                content=ft.Column(
                    controls=[
                        ft.ProgressRing(color=t.AZUL, width=32, height=32),
                        ft.Text("Cargando...", size=13, color=t.GRIS),
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=10,
                ),
                alignment=ft.Alignment.CENTER,
                expand=True,
            )
            page.update()
            pintar(SECCIONES_INFO[visibles[indice]][3])

        # Muestra la vista de configuración de cuenta y contraseña del usuario
        def abrir_cuenta():
            seccion_activa["en_cuenta"] = True
            rail.selected_index = None      # ninguna seccion del menu queda marcada
            area_contenido.content = ft.Container(
                content=ft.Column(
                    controls=[
                        ft.ProgressRing(color=t.AZUL, width=32, height=32),
                        ft.Text("Cargando...", size=13, color=t.GRIS),
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=10,
                ),
                alignment=ft.Alignment.CENTER,
                expand=True,
            )
            page.update()
            pintar(construir_cuenta)

        rail = ft.NavigationRail(
            selected_index=None if en_cuenta else seccion_inicial,
            # con muchas secciones solo se muestra la etiqueta de la seleccionada
            label_type=ft.NavigationRailLabelType.ALL if len(visibles) <= 6 else ft.NavigationRailLabelType.SELECTED,
            min_width=90,
            bgcolor=t.AZUL_FONDO,
            indicator_color=t.AZUL_CLARO,
            destinations=[
                ft.NavigationRailDestination(icon=SECCIONES_INFO[s][1], selected_icon=SECCIONES_INFO[s][2],
                                             label=SECCIONES_INFO[s][0])
                for s in visibles
            ],
            on_change=lambda e: mostrar_seccion(e.control.selected_index),
        )

        raiz.content = ft.Column(
            controls=[
                encabezado,
                franja,
                ft.Row(controls=[rail, ft.VerticalDivider(width=1), area_contenido], expand=True),
            ],
            expand=True,
            spacing=0,
        )
        # Si la contraseña es la inicial o estaba en cuenta, abre "Mi cuenta"; sino abre la sección que estaba activa
        if sesion.debe_cambiar_password or en_cuenta:
            abrir_cuenta()
        else:
            mostrar_seccion(seccion_inicial)
        page.run_task(actualizar_reloj)

    mostrar_login()


if __name__ == "__main__":
    ft.run(main, assets_dir=str(t.ASSETS))
