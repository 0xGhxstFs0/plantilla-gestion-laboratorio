# Configuracion de ejemplo para SIG-LCQ.
# Copia este archivo como config.py y ajusta los valores de tu entorno.

DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "tu_usuario",
    "password": "tu_password",
    "database": "sig_lcq",
    # Ruta al certificado CA para conexiones MySQL en la nube (vacio para conexion local sin SSL).
    # Ejemplo relativo a la raiz del proyecto: "certs/ca.pem"
    "ssl_ca": "",
}

# Datos generales e imagen institucional visibles en la interfaz y en los reportes.
APP_CONFIG = {
    "institucion": "Nombre de la Institucion",
    "area": "Laboratorio de Quimica General",
    "logo": "assets/logo.png",
    "icono": "assets/icono.ico",
}
