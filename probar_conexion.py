"""
probar_conexion.py — Diagnóstico de la base SQLite de SaludAI-BD
=================================================================
Uso:  python probar_conexion.py
"""
import sqlite3
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
from config import DB  # noqa: E402

TABLAS = ["provincia", "canton", "carrera", "periodo", "persona", "estudiante",
          "medico", "historial_medico", "detalle_historial", "lectura_iot",
          "atencion", "prediccion"]

print("=" * 55)
print("  SaludAI-BD — Diagnóstico de SQLite")
print("=" * 55)

ruta = Path(DB["ruta"])
print(f"\n[1] SQLite {sqlite3.sqlite_version} (se necesita 3.31 o superior)")
if tuple(int(x) for x in sqlite3.sqlite_version.split(".")[:2]) < (3, 31):
    sys.exit("[X] Versión de SQLite demasiado vieja: actualiza Python.")

print(f"[2] Archivo: {ruta}")
if not ruta.exists():
    sys.exit("[X] No existe. Créalo con:\n"
             "    python database/importar_dump_postgres.py saludai_bd.sql\n"
             "    (o arranca la app: crea las tablas vacías).")
print(f"    OK ({ruta.stat().st_size / 1024:.0f} KB)")

conn = sqlite3.connect(ruta)
conn.execute("PRAGMA foreign_keys = ON;")
print("\n[3] Filas por tabla:")
for t in TABLAS:
    try:
        n = conn.execute(f"SELECT COUNT(*) FROM {t};").fetchone()[0]
        print(f"    {t:<18} {n:>6}")
    except sqlite3.Error as e:
        print(f"    {t:<18} ERROR: {e}")

malas = conn.execute("PRAGMA foreign_key_check;").fetchall()
print("\n[4] Claves foráneas:", "OK" if not malas else f"{len(malas)} filas con problemas")
conn.close()
print("\nTodo listo. Arranca con:  streamlit run app.py")
