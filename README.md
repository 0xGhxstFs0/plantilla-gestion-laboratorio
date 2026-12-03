# SIG-LCQ - Sistema de Gestion de Laboratorio de Quimica

Aplicacion de escritorio desarrollada en Python con Flet y MySQL (`mysql-connector-python`, SQL directo sin ORM) para la administracion de practicas, horarios, inventario de materiales y reactivos, prestamos, bitacora de movimientos, incidencias, control de horas de residentes y usuarios por rol.

## Requisitos

- Python 3.10 o superior
- MySQL 8.0.16 o superior (local o en la nube)
- Cliente `mysqldump` en el `PATH` del sistema (opcional, solo para generar respaldos desde la seccion de Usuarios)
- Dependencias de Python indicadas en `requirements.txt`:

```bash
pip install -r requirements.txt
```

## Configuracion de la base de datos

1. Crea la estructura de la base de datos ejecutando `schema.sql` en tu servidor MySQL:

```bash
mysql -u root -p < schema.sql
```

2. (Opcional) Carga los datos ficticios de ejemplo con `seed_ejemplo.sql`:

```bash
mysql -u root -p < seed_ejemplo.sql
```

3. Crea el archivo de configuracion local copiando la plantilla `config.example.py` como `config.py`:

```bash
# En Windows (PowerShell o CMD)
copy config.example.py config.py

# En Linux o macOS
cp config.example.py config.py
```

4. Edita `config.py` con tus credenciales de MySQL en `DB_CONFIG`:

```python
DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "tu_usuario",
    "password": "tu_password",
    "database": "sig_lcq",
    "ssl_ca": "",
}
```

### Conexion local o en la nube

La conexion se centraliza en `obtener_conexion()` dentro de `conexion_bd.py` y se adapta segun lo indicado en `config.py`:

- **MySQL local:** deja `"ssl_ca": ""` vacio y configura `"host": "localhost"` y `"port": 3306`.
- **MySQL en la nube (remoto):** indica el `host`, `port`, usuario y contrasena del proveedor y asigna en `"ssl_ca"` la ruta al certificado CA (por ejemplo `"certs/ca.pem"` relativo a la raiz del proyecto). Si `"ssl_ca"` tiene valor, la aplicacion habilita SSL automaticamente.

### Personalizacion de institucion y logotipo

En `config.py` puedes ajustar `APP_CONFIG` para mostrar el nombre de tu institucion, el area y la ruta del logotipo e icono utilizados en la interfaz y en los reportes PDF/Excel (`assets/logo.png` y `assets/icono.ico` por defecto).

## Credenciales temporales de ejemplo (`seed_ejemplo.sql`)

Si cargaste `seed_ejemplo.sql`, las cuentas de prueba disponibles son:

| Usuario | Rol | Contrasena temporal |
| --- | --- | --- |
| `admin` | Responsable | `Temporal2026` |
| `docente1` | Docente | `Temporal2026` |
| `residente1` | Residente | `Temporal2026` |
| `alumno1` | Alumno | `Temporal2026` |

Al iniciar sesion por primera vez con estas cuentas de ejemplo, el sistema abrira la pantalla **Mi cuenta** para cambiar la contrasena temporal. Se recomienda cambiarlas o eliminar las cuentas de prueba antes de usar el sistema en produccion.

## Ejecucion

Para validar la configuracion y conectividad con MySQL:

```bash
python probar_conexion.py
```

Para iniciar la aplicacion de escritorio:

```bash
python main.py
```
