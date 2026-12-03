"""
probar_conexion.py
Script rapido para verificar que la conexion a la base de datos funciona
y que las consultas principales devuelven resultados sin errores.
Ejecutar con:
    python probar_conexion.py
"""

import sys

try:
    from conexion_bd import ConexionBD, obtener_conexion
except ImportError as e:
    print(f"ERROR importando conexion_bd: {e}")
    sys.exit(1)

print("=" * 60)
print("PRUEBA 0: Conexion directa con obtener_conexion()")
try:
    conn = obtener_conexion()
    print(f"  OK  - Conexion establecida (server_info: {conn.get_server_info()})")
    conn.close()
except Exception as e:
    print(f"  FAIL - No se pudo conectar con MySQL: {e}")
    sys.exit(1)

bd = ConexionBD()

# --- 1. Autenticacion ---
print("=" * 60)
print("PRUEBA 1: Autenticacion con usuario de ejemplo")
usuario_ok = bd.autenticar("admin", "Temporal2026")
if usuario_ok:
    print(f"  OK  - Usuario autenticado: {usuario_ok['nombre']} ({usuario_ok['rol']})")
elif bd.ultimo_error:
    print(f"  FAIL - {bd.ultimo_error}")
else:
    print("  AVISO - El usuario de ejemplo 'admin' no existe o tiene otra contrasena (carga seed_ejemplo.sql para probarlo).")

# --- 2. Inventario ---
print("=" * 60)
print("PRUEBA 2: listar_inventario()")
filas = bd.listar_inventario()
if filas:
    print(f"  OK  - {len(filas)} articulos. Primeros 3:")
    for f in filas[:3]:
        print(f"    {f}")
elif bd.ultimo_error:
    print(f"  FAIL - {bd.ultimo_error}")
else:
    print("  OK  - Inventario vacio (sin articulos cargados aun)")

# --- 3. Horario ---
print("=" * 60)
print("PRUEBA 3: listar_horario()")
horario = bd.listar_horario()
if horario:
    print(f"  OK  - {len(horario)} registros. Primero:")
    print(f"    {horario[0]}")
elif bd.ultimo_error:
    print(f"  FAIL - {bd.ultimo_error}")
else:
    print("  OK  - Sin horarios registrados")

# --- 4. Dashboard ---
print("=" * 60)
print("PRUEBA 4: contadores_dashboard()")
dash = bd.contadores_dashboard()
if bd.ultimo_error:
    print(f"  FAIL - {bd.ultimo_error}")
else:
    print(f"  OK  - Contadores: {dash}")

# --- 5. Categorias ---
print("=" * 60)
print("PRUEBA 5: Categorias en la BD")
cats = bd.consultar("SELECT id_categoria, nombre, tipo FROM categorias ORDER BY nombre")
if cats:
    print(f"  OK  - {len(cats)} categorias:")
    for c in cats:
        print(f"    {c}")
elif bd.ultimo_error:
    print(f"  FAIL - {bd.ultimo_error}")
else:
    print("  AVISO - Tabla categorias vacia")

# --- 6. Practicas ---
print("=" * 60)
print("PRUEBA 6: listar_practicas()")
practicas = bd.listar_practicas()
if practicas:
    print(f"  OK  - {len(practicas)} practicas. Primera:")
    print(f"    {practicas[0]}")
elif bd.ultimo_error:
    print(f"  FAIL - {bd.ultimo_error}")
else:
    print("  OK  - Sin practicas registradas")

print("=" * 60)
print("FIN DE PRUEBAS")
