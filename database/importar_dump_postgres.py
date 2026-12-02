"""
importar_dump_postgres.py — Convierte un pg_dump de PostgreSQL en una base SQLite
===============================================================================
Uso (desde la carpeta del proyecto):

    python database/importar_dump_postgres.py ruta/al/saludai_bd.sql
    python database/importar_dump_postgres.py ruta/al/saludai_bd.sql salida.db

Lee los bloques  COPY tabla (cols) FROM stdin;  del dump, crea el esquema de
saludai_bd_ddl.sql (versión SQLite) y carga los datos. Si la base ya existe,
la reemplaza.
"""
import sqlite3
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
DDL = AQUI / "saludai_bd_ddl.sql"

# Orden que respeta las claves foráneas
ORDEN = ["provincia", "canton", "carrera", "periodo", "persona", "estudiante",
         "medico", "historial_medico", "detalle_historial", "lectura_iot",
         "atencion", "prediccion"]

_ESC = {"t": "\t", "n": "\n", "r": "\r", "\\": "\\", "b": "\b", "f": "\f", "v": "\v"}


def _valor(txt: str):
    """Decodifica un campo del formato texto de COPY (\\N = NULL)."""
    if txt == "\\N":
        return None
    if "\\" not in txt:
        return txt
    out, i = [], 0
    while i < len(txt):
        c = txt[i]
        if c == "\\" and i + 1 < len(txt):
            out.append(_ESC.get(txt[i + 1], txt[i + 1]))
            i += 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


def leer_copy(ruta_dump: Path) -> dict[str, tuple[list[str], list[list]]]:
    """{tabla: (columnas, filas)} a partir de los bloques COPY del dump."""
    tablas, actual = {}, None
    for linea in ruta_dump.read_text(encoding="utf-8").splitlines():
        if actual is None:
            if linea.startswith("COPY ") and linea.rstrip().endswith("FROM stdin;"):
                cabecera = linea[5:linea.index(" FROM stdin")]
                nombre, cols = cabecera.split(" (", 1)
                nombre = nombre.split(".")[-1].strip('"')
                cols = [c.strip().strip('"') for c in cols.rstrip(")").split(",")]
                actual = (nombre, cols, [])
        elif linea == "\\.":
            tablas[actual[0]] = (actual[1], actual[2])
            actual = None
        else:
            actual[2].append([_valor(c) for c in linea.split("\t")])
    return tablas


def importar(ruta_dump: Path, ruta_db: Path) -> None:
    tablas = leer_copy(ruta_dump)
    if ruta_db.exists():
        ruta_db.unlink()
    conn = sqlite3.connect(ruta_db)
    conn.executescript(DDL.read_text(encoding="utf-8"))
    conn.execute("PRAGMA foreign_keys = ON;")
    for t in ORDEN:
        if t not in tablas:
            print(f"  (sin datos para {t})")
            continue
        cols, filas = tablas[t]
        marcas = ",".join("?" * len(cols))
        conn.executemany(f"INSERT INTO {t} ({','.join(cols)}) VALUES ({marcas});", filas)
        print(f"  {t:<18} {len(filas):>6} filas")
    conn.commit()
    malas = conn.execute("PRAGMA foreign_key_check;").fetchall()
    conn.close()
    if malas:
        print(f"\n⚠ {len(malas)} filas violan claves foráneas: {malas[:5]}")
    else:
        print(f"\nListo → {ruta_db}  (claves foráneas OK)")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    destino = Path(sys.argv[2]) if len(sys.argv) > 2 else AQUI / "saludai.db"
    importar(Path(sys.argv[1]), destino)
